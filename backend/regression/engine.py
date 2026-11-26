"""Document Regression Mode (S5): hash-based diffing, re-indexing, and non-destructive regression replay."""

from __future__ import annotations

import uuid
from pathlib import Path

from backend.agents.judge import EvaluationJudgeAgent
from backend.agents.runtime import RuntimeAgent
from backend.ingestion.processor import ingest_files
from backend.providers.base import LLMProvider
from backend.schemas.models import (
    AgentDefinition,
    DocumentDiffItem,
    EvalDataset,
    EvaluationScorecard,
    RegressionCaseDelta,
    RegressionReport,
)


class DocumentRegressionEngine:
    """Detects added/removed/modified documents via SHA-256 and replays the prior eval suite without mutating history."""

    def run(
        self,
        run_id: str,
        agent_def: AgentDefinition,
        previous_fingerprints: dict[str, str],
        previous_scorecard: EvaluationScorecard,
        dataset: EvalDataset,
        updated_file_paths: list[Path | str],
        provider: LLMProvider,
        judge: EvaluationJudgeAgent,
    ) -> RegressionReport:
        # 1. Re-ingest updated document folder & compute new SHA-256 fingerprints
        new_inventory, new_chunks = ingest_files(
            updated_file_paths,
            chunk_size=agent_def.chunking_config.chunk_size,
            chunk_overlap=agent_def.chunking_config.chunk_overlap,
        )
        new_fingerprints = new_inventory.fingerprints

        # 2. Compute document diffs
        all_names = sorted(set(previous_fingerprints.keys()) | set(new_fingerprints.keys()))
        diffs: list[DocumentDiffItem] = []
        changed_filenames: set[str] = set()
        for name in all_names:
            old_h = previous_fingerprints.get(name)
            new_h = new_fingerprints.get(name)
            if old_h is None and new_h is not None:
                diffs.append(DocumentDiffItem(filename=name, change_type="added", new_hash=new_h))
                changed_filenames.add(name)
            elif old_h is not None and new_h is None:
                diffs.append(DocumentDiffItem(filename=name, change_type="removed", previous_hash=old_h))
                changed_filenames.add(name)
            elif old_h != new_h:
                diffs.append(
                    DocumentDiffItem(
                        filename=name,
                        change_type="modified",
                        previous_hash=old_h,
                        new_hash=new_h,
                    )
                )
                changed_filenames.add(name)
            else:
                diffs.append(
                    DocumentDiffItem(
                        filename=name,
                        change_type="unchanged",
                        previous_hash=old_h,
                        new_hash=new_h,
                    )
                )

        # 3. Preserve original AgentDefinition verbatim and run against rebuilt index
        csvs = [p for p in updated_file_paths if str(p).lower().endswith(".csv")]
        runtime = RuntimeAgent(
            definition=agent_def,
            chunks=new_chunks,
            csv_files=csvs,
            provider=provider,
        )
        reg_id = f"reg_{uuid.uuid4().hex[:8]}"
        new_scorecard = judge.evaluate_dataset(
            runtime=runtime,
            dataset=dataset,
            chunks=new_chunks,
            iteration=previous_scorecard.iteration,
            label=f"regression_{reg_id}",
            enable_llm_audit=False,
        )

        # 4. Compare previous vs. new per-case results
        prev_map = {c.case_id: c for c in previous_scorecard.case_scores}
        case_meta = {c.id: c for c in dataset.cases}

        newly_broken: list[RegressionCaseDelta] = []
        resolved: list[RegressionCaseDelta] = []
        all_deltas: list[RegressionCaseDelta] = []

        for nc in new_scorecard.case_scores:
            pc = prev_map.get(nc.case_id)
            if not pc:
                continue
            delta = round(nc.overall_score - pc.overall_score, 3)
            if pc.passed and not nc.passed:
                status = "newly_broken"
            elif not pc.passed and nc.passed:
                status = "resolved"
            elif not pc.passed and not nc.passed:
                status = "still_failing"
            else:
                status = "still_passing"

            meta = case_meta.get(nc.case_id)
            impacted = [
                d for d in (meta.expected_source_documents if meta else []) if d in changed_filenames
            ]
            item = RegressionCaseDelta(
                case_id=nc.case_id,
                question=nc.question,
                previous_score=pc.overall_score,
                new_score=nc.overall_score,
                delta=delta,
                previous_passed=pc.passed,
                new_passed=nc.passed,
                status=status,
                impacted_documents=impacted,
            )
            all_deltas.append(item)
            if status == "newly_broken":
                newly_broken.append(item)
            elif status == "resolved":
                resolved.append(item)

        score_diff = round(new_scorecard.overall_score - previous_scorecard.overall_score, 3)
        recommendations: list[str] = []
        if newly_broken:
            recommendations.append(
                f"{len(newly_broken)} previously passing case(s) broke after document updates ({', '.join(c.case_id for c in newly_broken[:5])}). "
                "Update expected evaluation facts if policy numbers intentionally changed, or re-run Optimizer if retrieval degraded."
            )
        if any(d.change_type == "removed" for d in diffs):
            removed = [d.filename for d in diffs if d.change_type == "removed"]
            recommendations.append(
                f"Removed document(s) ({', '.join(removed)}) invalidated dependent test expectations; re-run Groundability Guard (Agent C)."
            )
        if not newly_broken and score_diff >= 0:
            recommendations.append(
                "No regression detected; existing agent definition remains stable across the updated knowledge base."
            )
        else:
            recommendations.append(
                "Historical evaluation artifacts were preserved intact; review per-case diffs before promoting the updated corpus."
            )

        return RegressionReport(
            regression_id=reg_id,
            run_id=run_id,
            previous_overall_score=previous_scorecard.overall_score,
            new_overall_score=new_scorecard.overall_score,
            score_difference=score_diff,
            document_diffs=diffs,
            newly_broken_cases=newly_broken,
            resolved_cases=resolved,
            all_case_deltas=all_deltas,
            recommended_actions=recommendations,
            previous_scorecard_ref=f"{run_id}/final_scorecard.json",
            new_scorecard=new_scorecard,
        )
