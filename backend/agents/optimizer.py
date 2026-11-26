"""Agent I — Targeted Configuration & Prompt Optimizer (Allowlisted Patches, Max 3 Iterations)."""

from __future__ import annotations

from copy import deepcopy

from backend.agents.base import load_prompt
from backend.schemas.models import (
    AgentDefinition,
    ConfigPatch,
    CriticReport,
    FailureCategory,
)

ALLOWLISTED_PATCH_KEYS = {
    "retrieval_config.top_k",
    "retrieval_config.bm25_weight",
    "retrieval_config.semantic_weight",
    "retrieval_config.enable_query_expansion",
    "retrieval_config.enable_reranking",
    "retrieval_config.min_relevance_threshold",
    "temperature",
    "system_prompt",
    "system_prompt_hi",
    "refusal_policy",
}


class OptimizerAgent:
    """Applies targeted allowlisted patches to an AgentDefinition based on Critic diagnoses."""

    agent_id = "agent_i"
    agent_name = "Optimizer"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("optimizer/system.txt")

    def propose_and_apply(
        self,
        definition: AgentDefinition,
        critic: CriticReport,
        iteration: int,
    ) -> tuple[AgentDefinition, list[ConfigPatch]]:
        if iteration < 1 or iteration > 3:
            raise ValueError("Optimizer iteration must be between 1 and 3.")

        updated = deepcopy(definition)
        patches: list[ConfigPatch] = []

        if critic.total_failures == 0:
            return updated, patches

        by_cat: dict[FailureCategory, list[str]] = {}
        for diag in critic.diagnoses:
            by_cat.setdefault(diag.primary_category, []).append(diag.case_id)

        # 1. Remediate RETRIEVAL_MISS
        if FailureCategory.RETRIEVAL_MISS in by_cat:
            affected = by_cat[FailureCategory.RETRIEVAL_MISS]
            old_k = updated.retrieval_config.top_k
            new_k = min(10, old_k + 2)
            if new_k != old_k:
                updated.retrieval_config.top_k = new_k
                patches.append(
                    ConfigPatch(
                        patch_key="retrieval_config.top_k",
                        previous_value=old_k,
                        new_value=new_k,
                        reason="Expanded retrieval depth to capture cross-document and secondary evidence chunks.",
                        target_failure_category=FailureCategory.RETRIEVAL_MISS,
                        affected_case_ids=affected,
                    )
                )
            if not updated.retrieval_config.enable_query_expansion:
                updated.retrieval_config.enable_query_expansion = True
                patches.append(
                    ConfigPatch(
                        patch_key="retrieval_config.enable_query_expansion",
                        previous_value=False,
                        new_value=True,
                        reason="Enabled bilingual Hindi-English query expansion to recover cross-lingual recall.",
                        target_failure_category=FailureCategory.RETRIEVAL_MISS,
                        affected_case_ids=affected,
                    )
                )
            if not updated.retrieval_config.enable_reranking:
                updated.retrieval_config.enable_reranking = True
                patches.append(
                    ConfigPatch(
                        patch_key="retrieval_config.enable_reranking",
                        previous_value=False,
                        new_value=True,
                        reason="Enabled lexical/code-aware reranking to promote exact source matches.",
                        target_failure_category=FailureCategory.RETRIEVAL_MISS,
                        affected_case_ids=affected,
                    )
                )
            old_bm25 = updated.retrieval_config.bm25_weight
            new_bm25 = 0.62 if old_bm25 < 0.6 else 0.48
            updated.retrieval_config.bm25_weight = new_bm25
            updated.retrieval_config.semantic_weight = round(1.0 - new_bm25, 2)
            patches.append(
                ConfigPatch(
                    patch_key="retrieval_config.bm25_weight",
                    previous_value=old_bm25,
                    new_value=new_bm25,
                    reason="Rebalanced hybrid BM25 vs. TF-IDF semantic fusion weight for improved evidence ranking.",
                    target_failure_category=FailureCategory.RETRIEVAL_MISS,
                    affected_case_ids=affected,
                )
            )

        # 2. Remediate WRONG_REFUSAL
        if FailureCategory.WRONG_REFUSAL in by_cat:
            affected = by_cat[FailureCategory.WRONG_REFUSAL]
            false_refusal = any(
                "falsely refused" in d.root_cause.lower()
                for d in critic.diagnoses
                if d.primary_category == FailureCategory.WRONG_REFUSAL
            )
            old_thresh = updated.retrieval_config.min_relevance_threshold
            if false_refusal:
                new_thresh = max(0.05, round(old_thresh - 0.04, 3))
                reason = "Relaxed overly aggressive retrieval cutoff that caused false refusals on valid in-scope queries."
            else:
                new_thresh = min(0.24, round(old_thresh + 0.04, 3))
                reason = "Tightened retrieval relevance threshold to block unsupported out-of-scope responses."
            if new_thresh != old_thresh:
                updated.retrieval_config.min_relevance_threshold = new_thresh
                patches.append(
                    ConfigPatch(
                        patch_key="retrieval_config.min_relevance_threshold",
                        previous_value=old_thresh,
                        new_value=new_thresh,
                        reason=reason,
                        target_failure_category=FailureCategory.WRONG_REFUSAL,
                        affected_case_ids=affected,
                    )
                )

        # 3. Remediate HALLUCINATION
        if FailureCategory.HALLUCINATION in by_cat:
            affected = by_cat[FailureCategory.HALLUCINATION]
            old_temp = updated.temperature
            new_temp = max(0.0, round(old_temp - 0.05, 2))
            if new_temp != old_temp:
                updated.temperature = new_temp
                patches.append(
                    ConfigPatch(
                        patch_key="temperature",
                        previous_value=old_temp,
                        new_value=new_temp,
                        reason="Lowered sampling temperature to reduce speculative claims and enforce factual fidelity.",
                        target_failure_category=FailureCategory.HALLUCINATION,
                        affected_case_ids=affected,
                    )
                )
            addendum = (
                "\nGROUNDING REINFORCEMENT (Optimizer Iter "
                f"{iteration}): Every number, policy rule, and part specification MUST appear verbatim in the retrieved passages. "
                "If a figure is absent, state that it is not documented instead of inferring."
            )
            if "GROUNDING REINFORCEMENT" not in updated.system_prompt:
                prev_prompt = updated.system_prompt
                updated.system_prompt = prev_prompt + addendum
                patches.append(
                    ConfigPatch(
                        patch_key="system_prompt",
                        previous_value=f"{prev_prompt[:120]}... ({len(prev_prompt)} chars)",
                        new_value=f"Appended strict numerical grounding clause (+{len(addendum)} chars)",
                        reason="Strengthened verbatim grounding and anti-hallucination constraints in system prompt.",
                        target_failure_category=FailureCategory.HALLUCINATION,
                        affected_case_ids=affected,
                    )
                )

        # 4. Remediate PROMPT_DEFECT (citations, language consistency, conciseness)
        if FailureCategory.PROMPT_DEFECT in by_cat or not patches:
            affected = by_cat.get(
                FailureCategory.PROMPT_DEFECT,
                [d.case_id for d in critic.diagnoses[:4]],
            )
            addendum = (
                f"\nCITATION & BILINGUAL CONTRACT (Optimizer Iter {iteration}): "
                "Always include exact inline citations [Source: <filename>, p.<page>]. "
                "When answering in Hindi (Devanagari) or Hinglish, keep the explanation in the user's language "
                "while preserving original English source filenames and page numbers verbatim."
            )
            if f"Optimizer Iter {iteration}" not in updated.system_prompt:
                prev_prompt = updated.system_prompt
                updated.system_prompt = prev_prompt + addendum
                patches.append(
                    ConfigPatch(
                        patch_key="system_prompt",
                        previous_value=f"{prev_prompt[:120]}... ({len(prev_prompt)} chars)",
                        new_value=f"Appended citation & bilingual contract (+{len(addendum)} chars)",
                        reason="Targeted prompt refinement for citation compliance and bilingual language consistency.",
                        target_failure_category=FailureCategory.PROMPT_DEFECT,
                        affected_case_ids=affected,
                    )
                )

        # Validate every patch key is strictly allowlisted
        for p in patches:
            if p.patch_key not in ALLOWLISTED_PATCH_KEYS:
                raise RuntimeError(f"Disallowed patch key attempted: {p.patch_key}")

        # Bump agent minor version cleanly
        major, minor, patch_num = (updated.version.split(".") + ["0", "0"])[:3]
        updated.version = f"{major}.{int(minor) + 1}.{patch_num}"

        return updated, patches
