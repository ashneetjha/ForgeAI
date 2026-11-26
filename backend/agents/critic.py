"""Agent H — Failure Critic (Root-Cause Classification & Evidence Analysis)."""

from __future__ import annotations

from collections import Counter

from backend.agents.base import load_prompt
from backend.schemas.models import (
    CriticReport,
    EvaluationScorecard,
    FailureCategory,
    FailureDiagnosis,
)


class CriticAgent:
    agent_id = "agent_h"
    agent_name = "Critic"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("critic/system.txt")

    def run(self, scorecard: EvaluationScorecard, iteration: int) -> CriticReport:
        failed_cases = [c for c in scorecard.case_scores if not c.passed]
        diagnoses: list[FailureDiagnosis] = []
        counts: Counter[str] = Counter()

        for cs in failed_cases:
            cat = cs.failure_category
            if cat == FailureCategory.NONE:
                cat = FailureCategory.PROMPT_DEFECT
            counts[cat.value] += 1

            retrieved_docs = [f"{p.filename} (score={p.relevance_score:.2f})" for p in cs.retrieved_passages[:3]]
            if cat == FailureCategory.RETRIEVAL_MISS:
                root_cause = (
                    f"Relevant source passages were missed or ranked too low for query '{cs.question[:70]}'."
                )
                evidence = f"Retrieved top chunks: {', '.join(retrieved_docs) or 'None'}; factual_score={cs.factual_correctness:.2f}."
                rec = "Increase retrieval top_k, enable bilingual query expansion & reranking, and rebalance BM25/semantic weights."
            elif cat == FailureCategory.WRONG_REFUSAL:
                if cs.refusal_required and not cs.refused:
                    root_cause = "Agent answered an out-of-scope or unsupported question instead of refusing."
                    evidence = f"refusal_required=True, actual refused=False; answer snippet: '{cs.actual_answer[:100]}'."
                    rec = "Tighten min_relevance_threshold and reinforce unsupported-topic refusal boundaries in system prompt."
                else:
                    root_cause = "Agent falsely refused an answerable in-scope question."
                    evidence = f"refusal_required=False, actual refused=True; top retrieved: {', '.join(retrieved_docs) or 'None'}."
                    rec = "Lower overly strict min_relevance_threshold and broaden retrieval recall (top_k + query expansion)."
            elif cat == FailureCategory.HALLUCINATION:
                root_cause = "Response contained claims or numbers not directly supported by retrieved passages."
                evidence = f"groundedness={cs.groundedness:.2f}, deterministic_citation_valid={cs.deterministic_citation_valid}."
                rec = "Strengthen strict grounding & inline citation constraints in prompt and reduce sampling temperature."
            else:
                root_cause = (
                    "Relevant passages were retrieved, but output formatting, citation tags, or language consistency fell short."
                )
                evidence = (
                    f"citation={cs.citation_correctness:.2f}, language={cs.language_consistency:.2f}, "
                    f"contract={cs.output_contract_compliance:.2f}, secondary={[t.value for t in cs.secondary_failures]}."
                )
                rec = "Refine prompt citation format instructions, bilingual response rules, and conciseness guidelines."

            diagnoses.append(
                FailureDiagnosis(
                    case_id=cs.case_id,
                    primary_category=cat,
                    secondary_tags=cs.secondary_failures,
                    root_cause=root_cause,
                    evidence=evidence,
                    recommended_fix=rec,
                )
            )

        if counts:
            top_cat = counts.most_common(1)[0][0]
            top_action = f"Prioritize targeted remediation for '{top_cat}' ({counts[top_cat]} failing case(s))."
        else:
            top_action = "All evaluation cases passed; no corrective patch required."

        return CriticReport(
            iteration=iteration,
            total_failures=len(failed_cases),
            counts_by_category=dict(counts),
            diagnoses=diagnoses,
            top_priority_action=top_action,
        )
