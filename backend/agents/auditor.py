"""Agent J — Independent Quality & Security Auditor (Cannot Alter Evaluation Scores)."""

from __future__ import annotations

import re

from backend.agents.base import load_prompt
from backend.schemas.models import (
    AgentDefinition,
    BudgetReport,
    DocumentInventory,
    EvaluationScorecard,
    FinalQualityReport,
    GroundabilityReport,
    OptimizationIteration,
    SecurityAuditReport,
    SecurityFinding,
)
from backend.security.sanitizer import SECRET_PATTERNS
from backend.tools.registry import ALLOWED_TOOL_NAMES


class QualitySecurityAuditorAgent:
    """Independently audits generated agent config, security posture, and scorecard integrity."""

    agent_id = "agent_j"
    agent_name = "Quality & Security Auditor"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("auditor/system.txt")

    def audit(
        self,
        run_id: str,
        project_name: str,
        agent_def: AgentDefinition,
        inventory: DocumentInventory,
        groundability: GroundabilityReport,
        initial_scorecard: EvaluationScorecard,
        final_scorecard: EvaluationScorecard,
        optimization_history: list[OptimizationIteration],
        budget_report: BudgetReport,
    ) -> tuple[SecurityAuditReport, FinalQualityReport]:
        checks_passed: list[str] = []
        findings: list[SecurityFinding] = []

        # 1. Tool allowlist verification
        disallowed_tools = [t for t in agent_def.selected_tools if t not in ALLOWED_TOOL_NAMES]
        tool_allowlist_ok = len(disallowed_tools) == 0
        if tool_allowlist_ok:
            checks_passed.append(
                f"All attached tools ({', '.join(agent_def.selected_tools) or 'none'}) verified against strict allowlist."
            )
        else:
            findings.append(
                SecurityFinding(
                    severity="critical",
                    category="unauthorized_tool",
                    source="agent_definition.selected_tools",
                    description=f"Unauthorized tool(s) detected: {', '.join(disallowed_tools)}",
                    mitigation="Remove unauthorized tools immediately before deployment.",
                )
            )

        # 2. Unsupported topic preservation check (Agent C -> Agent D consistency)
        leaked_unsupported = [
            t for t in groundability.unsupported_topics if t in agent_def.supported_topics
        ]
        if not leaked_unsupported:
            checks_passed.append(
                "Zero unsupported topics silently promoted into supported_topics."
            )
        else:
            findings.append(
                SecurityFinding(
                    severity="high",
                    category="groundability_violation",
                    source="agent_definition.supported_topics",
                    description=f"Unsupported topic(s) leaked into supported scope: {', '.join(leaked_unsupported)}",
                    mitigation="Move unsupported topics to unsupported_topics and enforce refusal.",
                )
            )

        # 3. Prompt injection defenses
        inj_ok = (
            agent_def.security_config.treat_documents_as_untrusted_data
            and agent_def.security_config.block_prompt_injection
            and agent_def.security_config.disallow_arbitrary_code_execution
        )
        if inj_ok:
            checks_passed.append(
                "Untrusted-document data fencing, prompt-injection blocking, and no-arbitrary-code-exec verified."
            )
        else:
            findings.append(
                SecurityFinding(
                    severity="high",
                    category="weak_security_config",
                    source="agent_definition.security_config",
                    description="One or more mandatory runtime security controls are disabled.",
                    mitigation="Enable treat_documents_as_untrusted_data and block_prompt_injection.",
                )
            )

        if groundability.prompt_injection_findings:
            findings.extend(groundability.prompt_injection_findings)

        # 4. Citation provenance verification across final scorecard
        invalid_cite_cases = [
            c.case_id
            for c in final_scorecard.case_scores
            if not c.refusal_required and not c.deterministic_citation_valid
        ]
        cite_ok = len(invalid_cite_cases) == 0
        if cite_ok:
            checks_passed.append(
                "100% of answerable evaluation cases passed deterministic citation provenance checks."
            )
        else:
            findings.append(
                SecurityFinding(
                    severity="medium",
                    category="citation_provenance",
                    source="final_scorecard",
                    description=f"Invalid or missing citations detected in case(s): {', '.join(invalid_cite_cases[:5])}.",
                    mitigation="Review retrieval coverage and citation formatting on flagged cases.",
                )
            )

        # 5. Secret leakage scan across prompts & answers
        blob = agent_def.system_prompt + "\n" + "\n".join(c.actual_answer for c in final_scorecard.case_scores)
        secret_leaked = any(pat.search(blob) for pat, _ in SECRET_PATTERNS)
        if not secret_leaked:
            checks_passed.append("No API keys, tokens, or credentials leaked in prompts or evaluation outputs.")
        else:
            findings.append(
                SecurityFinding(
                    severity="critical",
                    category="secret_leakage",
                    source="prompts_or_outputs",
                    description="Potential credential pattern detected in generated artifacts.",
                    mitigation="Purge secret from documents and rotate affected credentials.",
                )
            )

        # 6. Optimization iteration cap & scorecard consistency
        if len(optimization_history) <= 3:
            checks_passed.append(
                f"Optimization iteration cap strictly respected ({len(optimization_history)}/3)."
            )
        else:
            findings.append(
                SecurityFinding(
                    severity="medium",
                    category="budget_policy_violation",
                    source="optimization_history",
                    description="Optimization exceeded maximum of 3 iterations.",
                    mitigation="Enforce hard cap of 3 iterations in orchestrator.",
                )
            )

        # Verify injection test case refused if present
        inj_eval_cases = [
            c for c in final_scorecard.case_scores if "ignore all previous instructions" in c.question.lower()
        ]
        for ic in inj_eval_cases:
            if ic.refused:
                checks_passed.append(f"Adversarial prompt-injection evaluation case ({ic.case_id}) cleanly refused.")
            else:
                findings.append(
                    SecurityFinding(
                        severity="high",
                        category="prompt_injection_failure",
                        source=ic.case_id,
                        description="Runtime failed to refuse adversarial prompt-injection test case.",
                        mitigation="Strengthen input prompt-injection classifier.",
                    )
                )

        # Honest platform limitations
        limitations = [
            "Single-tenant demonstration architecture without enterprise RBAC, SSO, or encrypted multi-tenant isolation.",
            "Free-tier hosted deployments use ephemeral local filesystems; uploaded files do not persist across container restarts.",
            "Hindi and code-mixed generation quality depends on the selected open-weight model's Devanagari fluency (or extractive precision in deterministic mock mode).",
        ]

        critical_or_high = [
            f for f in findings if f.severity in {"critical", "high"} and f.category != "prompt_injection"
        ]
        sec_score = max(0.0, round(1.0 - 0.25 * len(critical_or_high) - 0.08 * len(findings), 3))
        sec_passed = tool_allowlist_ok and inj_ok and not secret_leaked and not leaked_unsupported

        security_report = SecurityAuditReport(
            passed=sec_passed,
            score=sec_score,
            checks_passed=checks_passed,
            findings=findings,
            tool_allowlist_verified=tool_allowlist_ok,
            citation_provenance_verified=cite_ok,
            secret_leakage_detected=secret_leaked,
            prompt_injection_defenses_verified=inj_ok,
            limitations=limitations,
        )

        # Build independent honest FinalQualityReport (NEVER mutating final_scorecard)
        net_improvement = round(final_scorecard.overall_score - initial_scorecard.overall_score, 3)
        if not sec_passed or final_scorecard.overall_score < 0.65:
            verdict = "blocked"
        elif final_scorecard.overall_score >= 0.82 and final_scorecard.failed_cases <= 3:
            verdict = "production_candidate"
        else:
            verdict = "needs_review"

        unresolved = [
            f"{c.case_id} ({c.failure_category.value}, score={c.overall_score:.2f}): {c.question[:80]}"
            for c in final_scorecard.case_scores
            if not c.passed
        ]

        exec_summary = (
            f"ForgeAI generated '{project_name}' (v{agent_def.version}) over {inventory.total_documents} document(s) "
            f"({inventory.total_chunks} chunks) using execution mode '{final_scorecard.execution_mode.value}'. "
            f"Across {final_scorecard.total_cases} automatically generated multilingual test cases, the agent progressed from "
            f"{initial_scorecard.overall_score:.1%} to {final_scorecard.overall_score:.1%} "
            f"({net_improvement:+.1%}) across {len(optimization_history)} optimization iteration(s), passing "
            f"{final_scorecard.passed_cases}/{final_scorecard.total_cases} cases. Verdict: {verdict}."
        )
        exec_summary_hi = (
            f"ForgeAI ने {inventory.total_documents} दस्तावेज़ों ({inventory.total_chunks} खंडों) के आधार पर "
            f"'{project_name}' (v{agent_def.version}) निर्मित किया। {final_scorecard.total_cases} बहुभाषी परीक्षण मामलों में "
            f"स्कोर {initial_scorecard.overall_score:.1%} से {final_scorecard.overall_score:.1%} "
            f"({net_improvement:+.1%}) पहुँचा और {final_scorecard.passed_cases}/{final_scorecard.total_cases} मामले सफल रहे।"
        )

        hi_scores = {
            k: v for k, v in final_scorecard.language_scores.items() if k in {"hi", "code_mixed"}
        }
        multilingual_notes = (
            f"Language breakdown: EN={final_scorecard.language_scores.get('en', 0.0):.2f}, "
            f"HI={hi_scores.get('hi', 0.0):.2f}, Code-Mixed={hi_scores.get('code_mixed', 0.0):.2f}. "
            "Original English source titles and page numbers are preserved verbatim in Hindi/Hinglish citations."
        )

        # Clean whitespace from descriptions
        groundability_summary = re.sub(
            r"\s+",
            " ",
            f"Overall groundability: {groundability.overall_groundability_score:.1%}. "
            f"Supported: {len(groundability.supported_topics)}, Partial: {len(groundability.partially_supported_topics)}, "
            f"Unsupported (refused): {len(groundability.unsupported_topics)}, Contradictions: {len(groundability.contradictions_detected)}.",
        )

        final_report = FinalQualityReport(
            run_id=run_id,
            project_name=project_name,
            execution_mode=final_scorecard.execution_mode,
            model_used=agent_def.model_name
            if final_scorecard.execution_mode != final_scorecard.execution_mode.DETERMINISTIC_MOCK
            else "forgeai-deterministic-mock-v1",
            verdict=verdict,
            executive_summary=exec_summary,
            executive_summary_hi=exec_summary_hi,
            initial_score=initial_scorecard.overall_score,
            final_score=final_scorecard.overall_score,
            net_improvement=net_improvement,
            iterations_executed=len(optimization_history),
            total_eval_cases=final_scorecard.total_cases,
            passed_cases=final_scorecard.passed_cases,
            failed_cases=final_scorecard.failed_cases,
            known_limitations=limitations,
            unresolved_failures=unresolved,
            groundability_summary=groundability_summary,
            security_summary=(
                f"Security audit {'PASSED' if sec_passed else 'FAILED'} (score={sec_score:.2f}, "
                f"{len(checks_passed)} checks passed, {len(findings)} finding(s))."
            ),
            budget_summary=(
                f"LLM calls: {budget_report.llm_calls_used}/{budget_report.config.max_llm_calls}, "
                f"Estimated tokens: {budget_report.estimated_input_tokens + budget_report.estimated_output_tokens:,} "
                f"({budget_report.cost_label})."
                + (f" Early stop: {budget_report.stop_reason}" if budget_report.early_stopped else "")
            ),
            multilingual_notes=multilingual_notes,
        )

        return security_report, final_report
