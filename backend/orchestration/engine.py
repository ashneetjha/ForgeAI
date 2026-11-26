"""Typed, stateful 10-agent orchestration engine with live SSE events, Human Checkpoint, and Budget Control."""

from __future__ import annotations

import asyncio
import threading
import time
import uuid
from copy import deepcopy
from pathlib import Path
from typing import Any, AsyncGenerator

from backend.agents.architect import AgentArchitectAgent
from backend.agents.auditor import QualitySecurityAuditorAgent
from backend.agents.critic import CriticAgent
from backend.agents.document_intelligence import DocumentIntelligenceAgent
from backend.agents.eval_designer import EvalDatasetDesignerAgent
from backend.agents.groundability import GroundabilityAnalystAgent
from backend.agents.intake import IntakeAnalystAgent
from backend.agents.judge import EvaluationJudgeAgent
from backend.agents.optimizer import OptimizerAgent
from backend.agents.runtime import RuntimeAgent
from backend.baseline.comparator import BaselineComparator
from backend.budgets.tracker import BudgetTracker
from backend.config import settings
from backend.ingestion.processor import ingest_files
from backend.providers.base import LLMProvider, provider_manager
from backend.regression.engine import DocumentRegressionEngine
from backend.retrieval.hybrid_rag import HybridRetriever
from backend.schemas.models import (
    ApproveRequirementsRequest,
    BudgetConfig,
    DocumentChunk,
    FactoryRunState,
    HumanCheckpointRecord,
    LanguageCode,
    OptimizationIteration,
    RegressionReport,
    RequirementsSpec,
    RetrievalConfig,
    ReviseRequirementsRequest,
    RunMode,
    RunStatus,
    StageStatus,
    StageTrace,
    utc_now_iso,
)
from backend.services.store import RunStore, run_store
from backend.tournament.engine import PromptTournamentEngine

STAGE_BLUEPRINT: list[tuple[str, str, str]] = [
    ("VALIDATION", "system", "Input & Security Validator"),
    ("DOCUMENT_INTELLIGENCE", "agent_b", "Document Intelligence Analyst"),
    ("INTAKE", "agent_a", "Intake & Requirements Analyst"),
    ("GROUNDABILITY", "agent_c", "Groundability & Safety Analyst"),
    ("HUMAN_CHECKPOINT", "human", "Human Approval Checkpoint"),
    ("AGENT_GENERATION", "agent_d", "Agent Architect"),
    ("EVALUATION_GENERATION", "agent_e", "Evaluation Dataset Designer"),
    ("PROMPT_TOURNAMENT", "tournament", "Prompt Tournament Engine"),
    ("RUNTIME_EVALUATION", "agent_f_g", "Runtime & Hybrid Judge (Initial)"),
    ("CRITIC_OPTIMIZER", "agent_h_i", "Critic–Optimizer Loop (<=3 iters)"),
    ("QUALITY_AUDIT", "agent_j", "Quality & Security Auditor"),
    ("FINAL_REPORT", "reporter", "Final Quality Report & Export"),
]


class RunEventBus:
    """Thread-safe pub/sub bus broadcasting real stage transitions over SSE."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._history: dict[str, list[dict[str, Any]]] = {}
        self._subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]]] = {}

    def publish(self, run_id: str, event_type: str, data: dict[str, Any]) -> None:
        event = {
            "event": event_type,
            "timestamp": utc_now_iso(),
            "run_id": run_id,
            "data": data,
        }
        with self._lock:
            self._history.setdefault(run_id, []).append(event)
            subs = list(self._subscribers.get(run_id, []))
        for loop, queue in subs:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event)
            except Exception:
                pass

    async def subscribe(self, run_id: str) -> AsyncGenerator[dict[str, Any], None]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        with self._lock:
            past = list(self._history.get(run_id, []))
            self._subscribers.setdefault(run_id, []).append((loop, queue))
        try:
            for item in past:
                yield item
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield item
                    if item.get("event") in {"run_completed", "run_failed", "awaiting_approval"}:
                        break
                except asyncio.TimeoutError:
                    yield {"event": "heartbeat", "timestamp": utc_now_iso(), "run_id": run_id, "data": {}}
        finally:
            with self._lock:
                subs = self._subscribers.get(run_id, [])
                self._subscribers[run_id] = [(lp, q) for lp, q in subs if q is not queue]


class FactoryOrchestrator:
    """Executes end-to-end ForgeAI runs synchronously or asynchronously in background threads."""

    def __init__(self, store: RunStore | None = None):
        self.store = store or run_store
        self.events = RunEventBus()
        self.agent_a = IntakeAnalystAgent()
        self.agent_b = DocumentIntelligenceAgent()
        self.agent_c = GroundabilityAnalystAgent()
        self.agent_d = AgentArchitectAgent()
        self.agent_e = EvalDatasetDesignerAgent()
        self.agent_g = EvaluationJudgeAgent()
        self.agent_h = CriticAgent()
        self.agent_i = OptimizerAgent()
        self.agent_j = QualitySecurityAuditorAgent()
        self.tournament_engine = PromptTournamentEngine()
        self.baseline_comparator = BaselineComparator()
        self.regression_engine = DocumentRegressionEngine()

        # Runtime caches for active runs (chunks + budget tracker)
        self._chunks_cache: dict[str, list[DocumentChunk]] = {}
        self._budget_cache: dict[str, BudgetTracker] = {}

    def _init_stages(self) -> list[StageTrace]:
        return [
            StageTrace(stage_id=sid, agent_id=aid, agent_name=aname, status=StageStatus.PENDING)
            for sid, aid, aname in STAGE_BLUEPRINT
        ]

    def _find_stage(self, run: FactoryRunState, stage_id: str) -> StageTrace:
        for st in run.stages:
            if st.stage_id == stage_id:
                return st
        st = StageTrace(stage_id=stage_id, agent_id=stage_id.lower(), agent_name=stage_id)
        run.stages.append(st)
        return st

    def _start_stage(self, run: FactoryRunState, stage_id: str, input_summary: str, iteration: int = 0) -> float:
        st = self._find_stage(run, stage_id)
        st.status = StageStatus.RUNNING
        st.started_at = utc_now_iso()
        st.iteration = iteration
        st.input_summary = input_summary
        run.current_stage = stage_id
        run.updated_at = utc_now_iso()
        self.store.save(run)
        self.events.publish(
            run.run_id,
            "stage_started",
            {"stage": stage_id, "agent": st.agent_name, "iteration": iteration, "summary": input_summary},
        )
        return time.perf_counter()

    def _complete_stage(
        self,
        run: FactoryRunState,
        stage_id: str,
        t0: float,
        output_summary: str,
        status: StageStatus = StageStatus.COMPLETED,
    ) -> None:
        st = self._find_stage(run, stage_id)
        st.status = status
        st.completed_at = utc_now_iso()
        st.duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        st.output_summary = output_summary
        run.updated_at = utc_now_iso()
        self.store.save(run)
        self.events.publish(
            run.run_id,
            "stage_completed",
            {
                "stage": stage_id,
                "status": status.value,
                "duration_ms": st.duration_ms,
                "summary": output_summary,
            },
        )

    def create_run(
        self,
        project_name: str,
        brief: str,
        file_paths: list[Path | str],
        mode: RunMode = RunMode.AUTONOMOUS,
        requested_language: LanguageCode = LanguageCode.BILINGUAL,
        provider_id: str = "auto",
        model_name: str | None = None,
        budget_config: BudgetConfig | None = None,
        retrieval_config: RetrievalConfig | None = None,
        run_id: str | None = None,
    ) -> FactoryRunState:
        provider = provider_manager.resolve(provider_id)
        resolved_model = model_name or (
            provider.list_models()[0] if provider.list_models() else "forgeai-deterministic-mock-v1"
        )
        rid = run_id or f"run_{uuid.uuid4().hex[:10]}"
        bcfg = budget_config or BudgetConfig(
            max_llm_calls=settings.forgeai_default_max_llm_calls,
            max_estimated_tokens=settings.forgeai_default_max_tokens,
            max_iterations=settings.forgeai_default_max_iterations,
        )
        tracker = BudgetTracker(config=bcfg, execution_mode=provider.execution_mode)
        self._budget_cache[rid] = tracker

        state = FactoryRunState(
            run_id=rid,
            project_name=project_name.strip() or "Untitled ForgeAI Agent",
            brief=brief.strip(),
            mode=mode,
            requested_language=requested_language,
            provider_id=provider.provider_id,
            model_name=resolved_model,
            execution_mode=provider.execution_mode,
            status=RunStatus.QUEUED,
            document_paths=[str(Path(p).resolve()) for p in file_paths],
            stages=self._init_stages(),
            budget_report=tracker.to_report(),
        )
        # Store initial retrieval preference in artifact references metadata if supplied
        if retrieval_config is not None:
            state.artifact_references["_retrieval_override"] = retrieval_config.model_dump_json()

        self.store.save(state)
        return state

    def launch_background(
        self,
        run_id: str,
        artifact_dir: Path | None = None,
        run_baseline: bool = False,
    ) -> None:
        thread = threading.Thread(
            target=self.execute_run,
            kwargs={"run_id": run_id, "artifact_dir": artifact_dir, "run_baseline": run_baseline},
            daemon=True,
        )
        thread.start()

    def execute_run(
        self,
        run_id: str,
        artifact_dir: Path | None = None,
        run_baseline: bool = False,
        enable_llm_judge: bool = False,
    ) -> FactoryRunState:
        """Execute stages 1..5, pause at Human Checkpoint if interactive, else continue through Final Report."""
        run = self.store.get(run_id)
        if not run:
            raise KeyError(f"Run {run_id} not found.")

        run.status = RunStatus.RUNNING
        run.updated_at = utc_now_iso()
        self.store.save(run)

        try:
            provider = provider_manager.resolve(run.provider_id)
            budget = self._budget_cache.get(run_id) or BudgetTracker(
                config=run.budget_report.config if run.budget_report else BudgetConfig(),
                execution_mode=provider.execution_mode,
            )
            self._budget_cache[run_id] = budget

            # Stage 1: VALIDATION
            t0 = self._start_stage(run, "VALIDATION", f"Validating brief and {len(run.document_paths)} file(s).")
            valid_paths = [Path(p) for p in run.document_paths if Path(p).is_file()]
            if not run.brief.strip():
                raise ValueError("Brief is empty.")
            if not valid_paths:
                raise ValueError("At least one valid document (PDF, TXT, MD, or CSV) is required.")
            self._complete_stage(run, "VALIDATION", t0, f"Validated {len(valid_paths)} readable document(s).")

            # Stage 2: DOCUMENT INTELLIGENCE (Agent B)
            t0 = self._start_stage(run, "DOCUMENT_INTELLIGENCE", f"Extracting and indexing {len(valid_paths)} files.")
            inventory, chunks = self.agent_b.run(valid_paths)
            run.document_inventory = inventory
            run.document_fingerprints = inventory.fingerprints
            self._chunks_cache[run_id] = chunks
            self._complete_stage(
                run,
                "DOCUMENT_INTELLIGENCE",
                t0,
                f"Indexed {inventory.total_documents} docs -> {inventory.total_chunks} chunks "
                f"(languages: {', '.join(lang.value for lang in inventory.languages_detected)}).",
            )

            # Stage 3: INTAKE (Agent A)
            t0 = self._start_stage(run, "INTAKE", "Analyzing natural-language brief and document inventory.")
            reqs = self.agent_a.run(
                project_name=run.project_name,
                brief=run.brief,
                inventory=inventory,
                mode=run.mode,
                requested_language=run.requested_language,
                provider=provider,
                model_name=run.model_name,
                budget=budget,
            )
            run.requirements = reqs
            run.budget_report = budget.to_report()
            self._complete_stage(
                run,
                "INTAKE",
                t0,
                f"Extracted {len(reqs.must_answer_topics)} topics, {len(reqs.required_tools)} tool(s), "
                f"{len(reqs.unresolved_questions)} clarifying question(s).",
            )

            # Stage 4: GROUNDABILITY (Agent C)
            t0 = self._start_stage(run, "GROUNDABILITY", "Checking topic groundability, conflicts, and prompt injections.")
            retriever = HybridRetriever(chunks)
            ground = self.agent_c.run(reqs, inventory, chunks, retriever=retriever)
            run.groundability_report = ground
            self._complete_stage(
                run,
                "GROUNDABILITY",
                t0,
                f"Groundability={ground.overall_groundability_score:.1%} "
                f"(supported={len(ground.supported_topics)}, partial={len(ground.partially_supported_topics)}, "
                f"unsupported={len(ground.unsupported_topics)}, injections={len(ground.prompt_injection_findings)}).",
            )

            # Stage 5: HUMAN CHECKPOINT (S3)
            if run.mode == RunMode.INTERACTIVE:
                st = self._find_stage(run, "HUMAN_CHECKPOINT")
                st.status = StageStatus.WAITING
                st.started_at = utc_now_iso()
                st.input_summary = "Awaiting human review and approval of generated requirements."
                run.human_checkpoint = HumanCheckpointRecord(
                    mode=RunMode.INTERACTIVE,
                    status="pending",
                    original_requirements=deepcopy(reqs),
                    approved_requirements=deepcopy(reqs),
                    reviewer_note="Pending reviewer approval.",
                )
                run.status = RunStatus.AWAITING_APPROVAL
                run.current_stage = "HUMAN_CHECKPOINT"
                run.updated_at = utc_now_iso()
                self.store.save(run)
                self.events.publish(
                    run_id,
                    "awaiting_approval",
                    {"stage": "HUMAN_CHECKPOINT", "requirements": reqs.model_dump()},
                )
                return run

            # Autonomous mode: explicitly record conservative bypass
            t0 = self._start_stage(run, "HUMAN_CHECKPOINT", "Autonomous mode configured — applying conservative assumptions.")
            run.human_checkpoint = HumanCheckpointRecord(
                mode=RunMode.AUTONOMOUS,
                status="bypassed_autonomous",
                original_requirements=deepcopy(reqs),
                approved_requirements=deepcopy(reqs),
                human_edits=[],
                reviewer_note="Bypassed via explicit autonomous mode configuration; conservative grounding assumptions enforced.",
            )
            self._complete_stage(
                run,
                "HUMAN_CHECKPOINT",
                t0,
                "Autonomous checkpoint recorded (original requirements preserved).",
                status=StageStatus.COMPLETED,
            )

            return self._continue_post_checkpoint(
                run=run,
                provider=provider,
                budget=budget,
                artifact_dir=artifact_dir,
                run_baseline=run_baseline,
                enable_llm_judge=enable_llm_judge,
            )

        except Exception as exc:
            run.status = RunStatus.FAILED
            run.error_message = str(exc)
            run.updated_at = utc_now_iso()
            cur = self._find_stage(run, run.current_stage)
            cur.status = StageStatus.FAILED
            cur.error = str(exc)
            self.store.save(run)
            self.events.publish(run_id, "run_failed", {"error": str(exc), "stage": run.current_stage})
            return run

    def approve_and_resume(
        self,
        run_id: str,
        payload: ApproveRequirementsRequest,
        background: bool = True,
    ) -> FactoryRunState:
        """Approve (or edit + approve) requirements at the S3 Human Checkpoint and resume execution."""
        run = self.store.get(run_id)
        if not run or not run.requirements:
            raise KeyError(f"Run {run_id} not found or has no requirements.")

        original = (
            run.human_checkpoint.original_requirements
            if run.human_checkpoint
            else deepcopy(run.requirements)
        )
        approved = deepcopy(payload.approved_requirements or run.requirements)

        # Apply any answers to clarifying questions
        if payload.question_answers:
            for q in approved.unresolved_questions:
                if q.id in payload.question_answers:
                    q.answered_value = payload.question_answers[q.id]

        edits = self._diff_requirements(original, approved)
        approved.version = original.version + (1 if edits else 0)
        run.requirements = approved
        run.human_checkpoint = HumanCheckpointRecord(
            mode=run.mode,
            status="revised" if edits else "approved",
            original_requirements=original,
            approved_requirements=approved,
            human_edits=edits,
            reviewer_note=payload.reviewer_note or "Approved by reviewer.",
        )

        st = self._find_stage(run, "HUMAN_CHECKPOINT")
        st.status = StageStatus.COMPLETED
        st.completed_at = utc_now_iso()
        st.output_summary = (
            f"Human checkpoint {'revised & approved' if edits else 'approved'} ({len(edits)} edit(s))."
        )
        run.status = RunStatus.RUNNING
        run.updated_at = utc_now_iso()
        self.store.save(run)
        self.events.publish(
            run_id,
            "checkpoint_approved",
            {"edits": edits, "note": run.human_checkpoint.reviewer_note},
        )

        def _resume() -> FactoryRunState:
            provider = provider_manager.resolve(run.provider_id)
            budget = self._budget_cache.get(run_id) or BudgetTracker(
                config=run.budget_report.config if run.budget_report else BudgetConfig(),
                execution_mode=provider.execution_mode,
            )
            self._budget_cache[run_id] = budget
            # Re-run groundability if human changed topics
            if edits:
                chunks = self.get_run_chunks(run)
                if run.document_inventory:
                    run.groundability_report = self.agent_c.run(
                        approved, run.document_inventory, chunks
                    )
            return self._continue_post_checkpoint(run=run, provider=provider, budget=budget)

        if background:
            threading.Thread(target=_resume, daemon=True).start()
            return run
        return _resume()

    def revise_requirements(
        self, run_id: str, payload: ReviseRequirementsRequest
    ) -> FactoryRunState:
        """Apply partial edits to requirements at the Human Checkpoint before approval."""
        run = self.store.get(run_id)
        if not run or not run.requirements:
            raise KeyError(f"Run {run_id} not found.")
        original = (
            run.human_checkpoint.original_requirements
            if run.human_checkpoint
            else deepcopy(run.requirements)
        )
        updated = deepcopy(run.requirements)
        if payload.must_answer_topics is not None:
            updated.must_answer_topics = payload.must_answer_topics
        if payload.must_refuse_topics is not None:
            updated.must_refuse_topics = payload.must_refuse_topics
        if payload.assumptions is not None:
            updated.assumptions = payload.assumptions
        if payload.target_users is not None:
            updated.target_users = payload.target_users
        if payload.response_tone is not None:
            updated.response_tone = payload.response_tone

        edits = self._diff_requirements(original, updated)
        updated.version = original.version + 1
        run.requirements = updated
        run.human_checkpoint = HumanCheckpointRecord(
            mode=run.mode,
            status="pending" if run.status == RunStatus.AWAITING_APPROVAL else "revised",
            original_requirements=original,
            approved_requirements=updated,
            human_edits=edits,
            reviewer_note=payload.reviewer_note or "Requirements revised.",
        )
        run.updated_at = utc_now_iso()
        self.store.save(run)
        return run

    def _continue_post_checkpoint(
        self,
        run: FactoryRunState,
        provider: LLMProvider,
        budget: BudgetTracker,
        artifact_dir: Path | None = None,
        run_baseline: bool = False,
        enable_llm_judge: bool = False,
    ) -> FactoryRunState:
        assert run.requirements is not None
        assert run.document_inventory is not None
        assert run.groundability_report is not None

        chunks = self.get_run_chunks(run)
        csv_files = [p for p in run.document_paths if p.lower().endswith(".csv")]
        retriever = HybridRetriever(chunks)

        # Stage 6: AGENT GENERATION (Agent D)
        t0 = self._start_stage(run, "AGENT_GENERATION", "Generating declarative AgentDefinition and 3 tournament prompt candidates.")
        retrieval_override: RetrievalConfig | None = None
        if "_retrieval_override" in run.artifact_references:
            try:
                retrieval_override = RetrievalConfig.model_validate_json(
                    run.artifact_references.pop("_retrieval_override")
                )
            except Exception:
                retrieval_override = None

        candidates = self.agent_d.build_prompt_candidates(run.requirements, run.groundability_report)
        initial_def = self.agent_d.run(
            requirements=run.requirements,
            groundability=run.groundability_report,
            provider_id=provider.provider_id,
            model_name=run.model_name,
            retrieval_config=retrieval_override,
        )
        run.agent_definition = initial_def
        self._complete_stage(
            run,
            "AGENT_GENERATION",
            t0,
            f"Generated {initial_def.agent_id} with {len(initial_def.selected_tools)} tool(s) and {len(candidates)} prompt candidates.",
        )

        # Stage 7: EVALUATION GENERATION (Agent E)
        t0 = self._start_stage(run, "EVALUATION_GENERATION", "Synthesizing >=20 grounded multilingual evaluation cases.")
        dataset = self.agent_e.run(
            run_id=run.run_id,
            requirements=run.requirements,
            inventory=run.document_inventory,
            chunks=chunks,
            groundability=run.groundability_report,
            min_cases=20,
        )
        run.evaluation_dataset = dataset
        self._complete_stage(
            run,
            "EVALUATION_GENERATION",
            t0,
            f"Generated {dataset.total_cases} cases (ans={dataset.answerable_count}, oos={dataset.out_of_scope_count}, "
            f"edge={dataset.edge_case_count}, hi/codemixed={dataset.hindi_or_codemixed_count}).",
        )

        # Stage 8: PROMPT TOURNAMENT (S1)
        t0 = self._start_stage(run, "PROMPT_TOURNAMENT", f"Competing {len(candidates)} prompt strategies across calibration & held-out splits.")
        tournament = self.tournament_engine.run(
            base_definition=initial_def,
            candidates=candidates,
            dataset=dataset,
            chunks=chunks,
            csv_files=csv_files,
            provider=provider,
            judge=self.agent_g,
            budget=budget,
        )
        run.prompt_tournament = tournament
        winning_cand = next(
            (c for c in tournament.candidates if c.candidate_id == tournament.winning_candidate_id),
            tournament.candidates[0],
        )
        active_def = deepcopy(initial_def)
        active_def.system_prompt = winning_cand.system_prompt
        active_def.system_prompt_hi = winning_cand.system_prompt_hi or active_def.system_prompt_hi
        run.agent_definition = active_def
        run.budget_report = budget.to_report()
        self._complete_stage(
            run,
            "PROMPT_TOURNAMENT",
            t0,
            f"Winner: {tournament.winning_strategy_name} (composite={winning_cand.composite_score:.3f}).",
        )

        # Stage 9: INITIAL FULL EVALUATION (Agents F + G)
        t0 = self._start_stage(run, "RUNTIME_EVALUATION", f"Executing {dataset.total_cases} evaluation cases through Agent F & Judge G.")
        runtime = RuntimeAgent(
            definition=active_def,
            chunks=chunks,
            csv_files=csv_files,
            provider=provider,
            retriever=retriever,
        )
        initial_scorecard = self.agent_g.evaluate_dataset(
            runtime=runtime,
            dataset=dataset,
            chunks=chunks,
            iteration=0,
            label="initial",
            judge_provider=provider if enable_llm_judge else None,
            judge_model=run.model_name,
            budget=budget,
            enable_llm_audit=enable_llm_judge,
        )
        run.initial_scorecard = initial_scorecard
        current_scorecard = initial_scorecard
        run.budget_report = budget.to_report()
        self._complete_stage(
            run,
            "RUNTIME_EVALUATION",
            t0,
            f"Initial scorecard: {initial_scorecard.overall_score:.1%} "
            f"({initial_scorecard.passed_cases}/{initial_scorecard.total_cases} passed).",
        )

        # Stage 10: CRITIC-OPTIMIZER LOOP (Agents H + I, Max 3 Iterations, Budget-Guarded)
        t0 = self._start_stage(run, "CRITIC_OPTIMIZER", "Running failure diagnosis and targeted optimization (max 3 iterations).")
        opt_history: list[OptimizationIteration] = []
        last_delta: float | None = None
        max_iters = min(budget.config.max_iterations, 3)

        for iter_num in range(1, max_iters + 1):
            if current_scorecard.failed_cases == 0:
                budget.mark_early_stop("All evaluation cases passed; zero failures remaining.")
                break

            stop, stop_reason = budget.should_stop_optimization(
                next_iteration=iter_num,
                current_score=current_scorecard.overall_score,
                last_delta=last_delta,
            )
            if stop:
                if stop_reason and not budget.early_stopped:
                    budget.mark_early_stop(stop_reason)
                break

            critic_report = self.agent_h.run(current_scorecard, iteration=iter_num)
            candidate_def, patches = self.agent_i.propose_and_apply(
                active_def, critic_report, iteration=iter_num
            )
            if not patches:
                budget.mark_early_stop("No additional allowlisted patches available.")
                break

            budget.record_iteration(iter_num, note=f"Applied {len(patches)} patch(es)")
            cand_runtime = RuntimeAgent(
                definition=candidate_def,
                chunks=chunks,
                csv_files=csv_files,
                provider=provider,
                retriever=retriever,
            )
            new_sc = self.agent_g.evaluate_dataset(
                runtime=cand_runtime,
                dataset=dataset,
                chunks=chunks,
                iteration=iter_num,
                label=f"iteration_{iter_num}",
                judge_provider=provider if enable_llm_judge else None,
                judge_model=run.model_name,
                budget=budget,
                enable_llm_audit=enable_llm_judge,
            )
            before_score = current_scorecard.overall_score
            after_score = new_sc.overall_score
            delta = round(after_score - before_score, 3)
            kept = after_score >= before_score

            opt_iter = OptimizationIteration(
                iteration=iter_num,
                critic_report=critic_report,
                patches_applied=patches,
                before_score=before_score,
                after_score=after_score,
                delta=delta,
                succeeded=delta > 0,
                kept_changes=kept,
                notes=(
                    f"Improved score by {delta:+.3f}; promoted v{candidate_def.version}."
                    if delta > 0
                    else (
                        f"Score unchanged ({delta:+.3f}); kept hardened config."
                        if kept
                        else f"Score regressed ({delta:+.3f}); reverted to previous agent definition."
                    )
                ),
                scorecard=new_sc,
            )
            opt_history.append(opt_iter)
            if kept:
                active_def = candidate_def
                current_scorecard = new_sc
            last_delta = delta
            run.optimization_history = opt_history
            run.agent_definition = active_def
            run.budget_report = budget.to_report()
            self.store.save(run)
            self.events.publish(
                run.run_id,
                "optimization_iteration",
                {
                    "iteration": iter_num,
                    "before_score": before_score,
                    "after_score": after_score,
                    "delta": delta,
                    "patches": len(patches),
                },
            )

        run.optimization_history = opt_history
        run.final_scorecard = current_scorecard
        run.agent_definition = active_def
        run.budget_report = budget.to_report()
        self._complete_stage(
            run,
            "CRITIC_OPTIMIZER",
            t0,
            f"Completed {len(opt_history)} iteration(s): {initial_scorecard.overall_score:.1%} -> {current_scorecard.overall_score:.1%}.",
        )

        # Optional HR Baseline Comparison (S4)
        if run_baseline or "hr" in run.project_name.lower() or "leave" in run.brief.lower():
            run.baseline_comparison = self.baseline_comparator.compare_hr(
                run_id=run.run_id,
                factory_scorecard=current_scorecard,
                dataset=dataset,
                chunks=chunks,
                csv_files=csv_files,
                provider=provider,
                model_name=run.model_name,
                judge=self.agent_g,
            )

        # Stage 11: QUALITY & SECURITY AUDIT (Agent J)
        t0 = self._start_stage(run, "QUALITY_AUDIT", "Performing independent security, provenance, and score-consistency audit.")
        sec_audit, final_report = self.agent_j.audit(
            run_id=run.run_id,
            project_name=run.project_name,
            agent_def=active_def,
            inventory=run.document_inventory,
            groundability=run.groundability_report,
            initial_scorecard=initial_scorecard,
            final_scorecard=current_scorecard,
            optimization_history=opt_history,
            budget_report=budget.to_report(),
        )
        run.security_audit = sec_audit
        run.final_report = final_report
        self._complete_stage(
            run,
            "QUALITY_AUDIT",
            t0,
            f"Audit {'PASSED' if sec_audit.passed else 'FAILED'} (score={sec_audit.score:.2f}, verdict={final_report.verdict}).",
        )

        # Stage 12: FINAL REPORT & ARTIFACT PERSISTENCE
        t0 = self._start_stage(run, "FINAL_REPORT", "Persisting immutable JSON artifacts and finalizing run.")
        run.budget_report = budget.to_report()
        run.status = (
            RunStatus.STOPPED_BUDGET
            if budget.early_stopped and "budget" in (budget.stop_reason or "").lower()
            else RunStatus.COMPLETED
        )
        out_dir = artifact_dir or (settings.artifacts_path / "runs" / run.run_id)
        self.store.save(run, write_artifact_dir=out_dir)
        self._complete_stage(
            run,
            "FINAL_REPORT",
            t0,
            f"Run completed with verdict '{final_report.verdict}' and {len(run.artifact_references)} artifacts exported.",
        )
        self.events.publish(
            run.run_id,
            "run_completed",
            {
                "status": run.status.value,
                "final_score": current_scorecard.overall_score,
                "verdict": final_report.verdict,
            },
        )
        return run

    def get_run_chunks(self, run: FactoryRunState) -> list[DocumentChunk]:
        if run.run_id in self._chunks_cache:
            return self._chunks_cache[run.run_id]
        # Resolve paths cleanly even if demo artifacts were generated on another machine / relative paths
        resolved_paths: list[Path] = []
        for raw in run.document_paths:
            p = Path(raw)
            if p.is_file():
                resolved_paths.append(p)
            else:
                # Try relative to demo_data directory by filename
                candidate = list(settings.demo_data_path.rglob(p.name))
                if candidate:
                    resolved_paths.append(candidate[0])
        chunk_size = run.agent_definition.chunking_config.chunk_size if run.agent_definition else 700
        chunk_overlap = run.agent_definition.chunking_config.chunk_overlap if run.agent_definition else 120
        _, chunks = ingest_files(resolved_paths, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self._chunks_cache[run.run_id] = chunks
        return chunks

    def chat_with_agent(
        self,
        run_id: str,
        message: str,
        output_language: LanguageCode | None = None,
        history: list[dict[str, str]] | None = None,
    ):
        run = self.store.get(run_id)
        if not run or not run.agent_definition:
            raise KeyError(f"Run {run_id} has no generated agent yet.")
        chunks = self.get_run_chunks(run)
        csv_files: list[Path] = []
        for raw in run.document_paths:
            p = Path(raw)
            if not p.is_file():
                matches = list(settings.demo_data_path.rglob(p.name))
                if matches:
                    p = matches[0]
            if p.is_file() and p.suffix.lower() == ".csv":
                csv_files.append(p)

        # Use configured live provider if available, otherwise fall back cleanly to deterministic mock
        try:
            provider = provider_manager.resolve(run.provider_id)
        except Exception:
            provider = provider_manager.mock

        runtime = RuntimeAgent(
            definition=run.agent_definition,
            chunks=chunks,
            csv_files=csv_files,
            provider=provider,
        )
        return runtime.answer(
            query=message,
            output_language=output_language,
            history=history or [],
        )

    def run_regression(
        self,
        run_id: str,
        updated_file_paths: list[Path | str],
        save_to_dir: Path | None = None,
    ) -> RegressionReport:
        run = self.store.get(run_id)
        if not run or not run.agent_definition or not run.final_scorecard or not run.evaluation_dataset:
            raise KeyError(f"Run {run_id} is not complete enough for regression testing.")

        try:
            provider = provider_manager.resolve(run.provider_id)
        except Exception:
            provider = provider_manager.mock

        report = self.regression_engine.run(
            run_id=run_id,
            agent_def=run.agent_definition,
            previous_fingerprints=run.document_fingerprints,
            previous_scorecard=run.final_scorecard,
            dataset=run.evaluation_dataset,
            updated_file_paths=updated_file_paths,
            provider=provider,
            judge=self.agent_g,
        )
        # Never overwrite historical evaluation artifacts; append regression report cleanly
        run.regression_reports.append(report)
        run.updated_at = utc_now_iso()
        self.store.save(run)

        if save_to_dir is not None:
            save_to_dir.mkdir(parents=True, exist_ok=True)
            out = save_to_dir / f"{report.regression_id}.json"
            out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return report

    @staticmethod
    def _diff_requirements(orig: RequirementsSpec, updated: RequirementsSpec) -> list[str]:
        diffs: list[str] = []
        if orig.must_answer_topics != updated.must_answer_topics:
            diffs.append(
                f"must_answer_topics changed: {orig.must_answer_topics} -> {updated.must_answer_topics}"
            )
        if orig.must_refuse_topics != updated.must_refuse_topics:
            diffs.append(
                f"must_refuse_topics changed: {orig.must_refuse_topics} -> {updated.must_refuse_topics}"
            )
        if orig.assumptions != updated.assumptions:
            diffs.append("assumptions updated by reviewer")
        if orig.target_users != updated.target_users:
            diffs.append(f"target_users changed: {orig.target_users} -> {updated.target_users}")
        if orig.response_tone != updated.response_tone:
            diffs.append(f"response_tone changed: '{orig.response_tone}' -> '{updated.response_tone}'")
        return diffs


orchestrator = FactoryOrchestrator()
