"""Prompt Tournament (S1): evaluates 3 prompt candidates across calibration & held-out validation splits."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from backend.agents.judge import EvaluationJudgeAgent
from backend.agents.runtime import RuntimeAgent
from backend.budgets.tracker import BudgetTracker
from backend.providers.base import LLMProvider
from backend.retrieval.hybrid_rag import HybridRetriever
from backend.schemas.models import (
    AgentDefinition,
    DocumentChunk,
    EvalDataset,
    ExecutionMode,
    PromptCandidateResult,
    PromptTournamentResult,
    RetrievalConfig,
)


class PromptTournamentEngine:
    """Runs 2–3 prompt candidates on identical documents & test splits and selects the empirical winner."""

    def run(
        self,
        base_definition: AgentDefinition,
        candidates: list[dict[str, str]],
        dataset: EvalDataset,
        chunks: list[DocumentChunk],
        csv_files: list[Path | str],
        provider: LLMProvider,
        judge: EvaluationJudgeAgent,
        budget: BudgetTracker | None = None,
    ) -> PromptTournamentResult:
        calibration_cases = [c for c in dataset.cases if c.split == "calibration"]
        validation_cases = [c for c in dataset.cases if c.split == "validation"]
        if not calibration_cases:
            calibration_cases = dataset.cases[:5]
            validation_cases = dataset.cases[5:]

        # Bound validation sample during live LLM tournament to stay within zero-cost budget while staying representative
        if provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK:
            eval_cal = calibration_cases[:3]
            eval_val = validation_cases[:6]
        else:
            eval_cal = calibration_cases
            eval_val = validation_cases

        retriever = HybridRetriever(chunks)
        results: list[PromptCandidateResult] = []

        # Each candidate strategy maps to a distinct retrieval/temperature emphasis alongside its system prompt
        strategy_profiles: dict[str, dict] = {
            "cand_strict_evidence": {
                "top_k": 5,
                "bm25_weight": 0.58,
                "semantic_weight": 0.42,
                "min_relevance_threshold": 0.11,
                "temperature": 0.05,
            },
            "cand_bilingual_advisor": {
                "top_k": 4,
                "bm25_weight": 0.50,
                "semantic_weight": 0.50,
                "min_relevance_threshold": 0.10,
                "temperature": 0.15,
            },
            "cand_analytical_tool": {
                "top_k": 6,
                "bm25_weight": 0.55,
                "semantic_weight": 0.45,
                "min_relevance_threshold": 0.09,
                "temperature": 0.10,
            },
        }

        for cand in candidates:
            cid = cand["candidate_id"]
            prof = strategy_profiles.get(cid, {})
            cand_def = deepcopy(base_definition)
            cand_def.system_prompt = cand["system_prompt"]
            cand_def.system_prompt_hi = cand.get("system_prompt_hi", base_definition.system_prompt_hi)
            cand_def.temperature = prof.get("temperature", base_definition.temperature)
            cand_def.retrieval_config = RetrievalConfig(
                method=base_definition.retrieval_config.method,
                top_k=prof.get("top_k", base_definition.retrieval_config.top_k),
                bm25_weight=prof.get("bm25_weight", 0.55),
                semantic_weight=prof.get("semantic_weight", 0.45),
                enable_reranking=True,
                enable_query_expansion=True,
                min_relevance_threshold=prof.get("min_relevance_threshold", 0.10),
            )

            runtime = RuntimeAgent(
                definition=cand_def,
                chunks=chunks,
                csv_files=csv_files,
                provider=provider,
                retriever=retriever,
            )

            cal_sc = judge.evaluate_dataset(
                runtime=runtime,
                dataset=dataset,
                chunks=chunks,
                iteration=0,
                label=f"tournament_cal_{cid}",
                budget=budget,
                subset_cases=eval_cal,
                enable_llm_audit=False,
            )
            val_sc = judge.evaluate_dataset(
                runtime=runtime,
                dataset=dataset,
                chunks=chunks,
                iteration=0,
                label=f"tournament_val_{cid}",
                budget=budget,
                subset_cases=eval_val,
                enable_llm_audit=False,
            )

            # Weight held-out validation higher (70%) than calibration (30%) to avoid overfitting
            composite = round(0.30 * cal_sc.overall_score + 0.70 * val_sc.overall_score, 3)
            weaknesses: list[str] = []
            if val_sc.citation_avg < 0.85:
                weaknesses.append(f"Lower citation coverage on validation split ({val_sc.citation_avg:.2f}).")
            if val_sc.refusal_avg < 0.95:
                weaknesses.append(f"Imperfect refusal precision ({val_sc.refusal_avg:.2f}).")
            if val_sc.language_avg < 0.88:
                weaknesses.append(f"Minor bilingual consistency drift ({val_sc.language_avg:.2f}).")
            if val_sc.correctness_avg < 0.80:
                weaknesses.append(f"Fact coverage on harder edge queries ({val_sc.correctness_avg:.2f}).")
            if not weaknesses:
                weaknesses.append("No critical defects observed; minor edge-case recall headroom remains.")

            results.append(
                PromptCandidateResult(
                    candidate_id=cid,
                    strategy_name=cand["strategy_name"],
                    description=cand["description"],
                    system_prompt=cand["system_prompt"],
                    system_prompt_hi=cand.get("system_prompt_hi", ""),
                    calibration_score=cal_sc.overall_score,
                    validation_score=val_sc.overall_score,
                    composite_score=composite,
                    metrics={
                        "groundedness": val_sc.groundedness_avg,
                        "correctness": val_sc.correctness_avg,
                        "citation": val_sc.citation_avg,
                        "refusal": val_sc.refusal_avg,
                        "contract": val_sc.contract_avg,
                        "language": val_sc.language_avg,
                    },
                    category_scores=val_sc.category_scores,
                    weaknesses=weaknesses,
                )
            )

        results.sort(key=lambda r: (r.composite_score, r.validation_score, r.metrics.get("citation", 0.0)), reverse=True)
        winner = results[0]
        runner_up = results[1] if len(results) > 1 else None
        margin = round(winner.composite_score - runner_up.composite_score, 3) if runner_up else 0.0

        reason = (
            f"Selected '{winner.strategy_name}' ({winner.candidate_id}) with composite score {winner.composite_score:.3f} "
            f"(validation={winner.validation_score:.3f}, calibration={winner.calibration_score:.3f})"
            + (
                f", outperforming runner-up '{runner_up.strategy_name}' by {margin:+.3f}."
                if runner_up
                else "."
            )
        )

        return PromptTournamentResult(
            candidates=results,
            winning_candidate_id=winner.candidate_id,
            winning_strategy_name=winner.strategy_name,
            selection_reason=reason,
            calibration_case_count=len(eval_cal),
            validation_case_count=len(eval_val),
        )
