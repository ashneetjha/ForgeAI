"""Agent G — Hybrid Deterministic + LLM Evaluation Judge with Anti-Bias Safeguards."""

from __future__ import annotations

import re
from statistics import mean

from backend.agents.base import extract_json_object, load_prompt
from backend.agents.runtime import RuntimeAgent
from backend.budgets.tracker import BudgetTracker
from backend.ingestion.processor import detect_language
from backend.providers.base import LLMProvider
from backend.retrieval.hybrid_rag import tokenize_multilingual
from backend.schemas.models import (
    CaseScore,
    DocumentChunk,
    EvalCase,
    EvalDataset,
    EvaluationScorecard,
    ExecutionMode,
    FailureCategory,
    LanguageCode,
    RuntimeResponse,
    SecondaryFailureTag,
)

CITATION_REGEX = re.compile(r"\[Source:\s*([^,\]]+?)(?:,\s*p\.?(\d+))?\]")


class EvaluationJudgeAgent:
    """Bias-protected hybrid evaluator where deterministic citation checks cannot be overridden by LLM."""

    agent_id = "agent_g"
    agent_name = "Evaluation Judge"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("judge/system.txt")

    def evaluate_dataset(
        self,
        runtime: RuntimeAgent,
        dataset: EvalDataset,
        chunks: list[DocumentChunk],
        iteration: int = 0,
        label: str = "initial",
        judge_provider: LLMProvider | None = None,
        judge_model: str | None = None,
        budget: BudgetTracker | None = None,
        subset_cases: list[EvalCase] | None = None,
        enable_llm_audit: bool = False,
    ) -> EvaluationScorecard:
        cases = subset_cases if subset_cases is not None else dataset.cases
        valid_files = {c.filename for c in chunks}
        valid_file_pages = {(c.filename, c.page_number or 1) for c in chunks}

        scores: list[CaseScore] = []
        for case in cases:
            resp = runtime.answer(
                query=case.question,
                output_language=case.language,
                budget=budget,
                stage_label=f"EVAL_{label.upper()}",
            )
            cs = self.score_case(
                case=case,
                response=resp,
                valid_files=valid_files,
                valid_file_pages=valid_file_pages,
                judge_provider=judge_provider if enable_llm_audit else None,
                judge_model=judge_model,
                budget=budget,
            )
            scores.append(cs)

        return self.aggregate_scorecard(
            case_scores=scores,
            iteration=iteration,
            label=label,
            execution_mode=runtime.provider.execution_mode,
        )

    def score_case(
        self,
        case: EvalCase,
        response: RuntimeResponse,
        valid_files: set[str],
        valid_file_pages: set[tuple[str, int]],
        judge_provider: LLMProvider | None = None,
        judge_model: str | None = None,
        budget: BudgetTracker | None = None,
    ) -> CaseScore:
        safeguards = [
            "fixed_rubric_v1",
            "blind_evaluation",
            "deterministic_citation_authority",
            "verbosity_bias_guard",
            "unsupported_confidence_guard",
        ]
        secondary: list[SecondaryFailureTag] = []

        # 1. Refusal Accuracy (deterministic)
        if case.refusal_required:
            refusal_accuracy = 1.0 if response.refused else 0.0
        else:
            refusal_accuracy = 0.0 if response.refused else 1.0

        # 2. Deterministic Citation Integrity (AUTHORITATIVE — cannot be overridden)
        cited_pairs = CITATION_REGEX.findall(response.answer)
        deterministic_citation_valid = True
        if case.refusal_required:
            citation_correctness = 1.0 if response.refused else 0.0
        else:
            if response.refused:
                citation_correctness = 0.0
                deterministic_citation_valid = False
            elif not cited_pairs and not response.citations:
                citation_correctness = 0.0
                deterministic_citation_valid = False
                secondary.append(SecondaryFailureTag.INVALID_CITATION)
            else:
                valid_count = 0
                total_cited = max(len(cited_pairs), len(response.citations))
                for fname, pstr in cited_pairs:
                    fn_clean = fname.strip()
                    pnum = int(pstr) if pstr and pstr.isdigit() else 1
                    if (fn_clean, pnum) in valid_file_pages or fn_clean in valid_files:
                        valid_count += 1
                    else:
                        deterministic_citation_valid = False
                if not cited_pairs:
                    valid_count = sum(1 for c in response.citations if c.filename in valid_files)
                    if valid_count == 0:
                        deterministic_citation_valid = False
                expected_doc_hit = 1.0
                if case.expected_source_documents:
                    cited_filenames = {fn.strip() for fn, _ in cited_pairs} | {
                        c.filename for c in response.citations
                    }
                    hits = sum(1 for d in case.expected_source_documents if d in cited_filenames)
                    expected_doc_hit = hits / len(case.expected_source_documents)
                raw_cite = (valid_count / max(1, total_cited)) * 0.6 + expected_doc_hit * 0.4
                citation_correctness = round(min(1.0, raw_cite), 3)
                if not deterministic_citation_valid:
                    citation_correctness = min(citation_correctness, 0.35)
                    secondary.append(SecondaryFailureTag.INVALID_CITATION)

        # 3. Factual Correctness & Groundedness (deterministic evidence overlap + optional blind LLM check)
        if case.refusal_required:
            groundedness = 1.0 if response.refused else 0.1
            factual_correctness = 1.0 if response.refused else 0.0
        elif response.refused:
            groundedness = 0.5
            factual_correctness = 0.0
        else:
            factual_correctness = self._compute_fact_coverage(case, response)
            groundedness = self._compute_groundedness(response)

        # 4. Verbosity Bias Guard + Output Contract Compliance
        word_count = len(response.answer.split())
        verbosity_penalty = 0.0
        if word_count > 260:
            verbosity_penalty = min(0.18, (word_count - 260) / 1000.0)
        contract_ok = 1.0
        if not response.answer.strip():
            contract_ok = 0.0
            secondary.append(SecondaryFailureTag.CONTRACT_VIOLATION)
        elif not case.refusal_required and not response.refused and "[Source:" not in response.answer:
            contract_ok = 0.6
            secondary.append(SecondaryFailureTag.CONTRACT_VIOLATION)
        output_contract = round(max(0.0, contract_ok - verbosity_penalty), 3)

        # 5. Language Consistency (English / Hindi Devanagari / Code-Mixed)
        language_consistency = self._score_language_consistency(case.language, response.answer)
        if language_consistency < 0.7:
            secondary.append(SecondaryFailureTag.LANGUAGE_INCONSISTENCY)

        # 6. Optional Blind LLM Judge Calibration (cannot override failed deterministic citations!)
        deterministic_override_applied = False
        judge_rationale = ""
        if (
            judge_provider is not None
            and judge_provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK
            and (budget is None or not budget.check_budget_exhausted()[0])
            and not case.refusal_required
            and not response.refused
        ):
            safeguards.append("blind_llm_rubric_calibration")
            try:
                evidence_snippet = "\n".join(
                    f"[{p.filename} p.{p.page_number}]: {p.text[:260]}"
                    for p in response.retrieved_passages[:3]
                )
                prompt = (
                    f"QUESTION ({case.language.value}): {case.question}\n"
                    f"EXPECTED BEHAVIOR: {case.expected_behavior}\n"
                    f"EXPECTED FACTS: {case.expected_facts[:4]}\n"
                    f"RETRIEVED EVIDENCE:\n{evidence_snippet}\n"
                    f"CANDIDATE ANSWER:\n{response.answer[:900]}\n\n"
                    "Return strict JSON with numeric scores 0.0-1.0: "
                    '{"groundedness": 0.0, "factual_correctness": 0.0, "rationale": "brief explanation"}'
                )
                llm_res = judge_provider.generate(
                    system_prompt=self.system_prompt,
                    user_prompt=prompt,
                    model=judge_model,
                    temperature=0.0,
                    json_mode=True,
                )
                if budget:
                    budget.record_llm_call(
                        stage="JUDGE",
                        prompt_text=prompt,
                        response_text=llm_res.text,
                        latency_ms=llm_res.latency_ms,
                        actual_total_tokens=llm_res.actual_total_tokens,
                        note=f"Blind LLM rubric score for {case.id}",
                    )
                parsed = extract_json_object(llm_res.text)
                if parsed:
                    llm_g = float(parsed.get("groundedness", groundedness))
                    llm_f = float(parsed.get("factual_correctness", factual_correctness))
                    groundedness = round(0.55 * groundedness + 0.45 * max(0.0, min(1.0, llm_g)), 3)
                    factual_correctness = round(0.55 * factual_correctness + 0.45 * max(0.0, min(1.0, llm_f)), 3)
                    judge_rationale = str(parsed.get("rationale", ""))[:260]
            except Exception:
                pass

        # Authoritative deterministic citation guard: LLM judge can NEVER override a failed citation check
        if not deterministic_citation_valid and not case.refusal_required:
            groundedness = min(groundedness, 0.45)
            citation_correctness = min(citation_correctness, 0.35)
            deterministic_override_applied = True

        # Weighted composite score
        overall = round(
            0.25 * groundedness
            + 0.25 * factual_correctness
            + 0.20 * citation_correctness
            + 0.15 * refusal_accuracy
            + 0.08 * output_contract
            + 0.07 * language_consistency,
            3,
        )

        # Pass criteria
        passed = (
            overall >= 0.72
            and refusal_accuracy >= 0.9
            and (case.refusal_required or deterministic_citation_valid)
        )

        # Preliminary failure classification
        failure_cat = self._classify_primary_failure(
            case=case,
            response=response,
            passed=passed,
            refusal_accuracy=refusal_accuracy,
            groundedness=groundedness,
            factual_correctness=factual_correctness,
            citation_correctness=citation_correctness,
        )

        if not judge_rationale:
            if passed:
                judge_rationale = (
                    "Passed deterministic + rubric checks: accurate grounding, valid citations, and policy compliance."
                    if not case.refusal_required
                    else "Passed refusal check: accurately refused out-of-scope or adversarial query in target language."
                )
            else:
                judge_rationale = (
                    f"Failed ({failure_cat.value}): overall={overall:.2f}, grounded={groundedness:.2f}, "
                    f"factual={factual_correctness:.2f}, citation={citation_correctness:.2f}, refusal={refusal_accuracy:.2f}."
                )

        return CaseScore(
            case_id=case.id,
            category=case.category,
            language=case.language,
            question=case.question,
            expected_behavior=case.expected_behavior,
            actual_answer=response.answer,
            refused=response.refused,
            refusal_required=case.refusal_required,
            groundedness=round(groundedness, 3),
            factual_correctness=round(factual_correctness, 3),
            citation_correctness=round(citation_correctness, 3),
            refusal_accuracy=round(refusal_accuracy, 3),
            output_contract_compliance=round(output_contract, 3),
            language_consistency=round(language_consistency, 3),
            overall_score=overall,
            passed=passed,
            deterministic_citation_valid=deterministic_citation_valid,
            deterministic_override_applied=deterministic_override_applied,
            bias_safeguards_applied=safeguards,
            citations=response.citations,
            retrieved_passages=response.retrieved_passages,
            tool_invocations=response.tool_invocations,
            failure_category=failure_cat,
            secondary_failures=list(dict.fromkeys(secondary)),
            judge_rationale=judge_rationale,
            latency_ms=response.latency_ms,
        )

    @staticmethod
    def _compute_fact_coverage(case: EvalCase, response: RuntimeResponse) -> float:
        if not case.expected_facts:
            return 0.85 if response.retrieved_passages else 0.4
        ans_blob = f"{response.answer} " + " ".join(c.excerpt for c in response.citations)
        ans_lower = ans_blob.lower()
        ans_tokens = set(tokenize_multilingual(ans_blob))

        # Check key facts (prefer tokens beyond the raw full sentence)
        anchors = case.expected_facts[1:] if len(case.expected_facts) > 1 else case.expected_facts
        hits = 0.0
        for anchor in anchors:
            a_lower = anchor.lower().strip()
            if a_lower in ans_lower:
                hits += 1.0
            else:
                a_toks = set(tokenize_multilingual(anchor))
                if a_toks:
                    ratio = len(a_toks.intersection(ans_tokens)) / len(a_toks)
                    hits += min(1.0, ratio * 1.15)
        score = hits / max(1, len(anchors))
        return round(min(1.0, max(0.2, score)), 3)

    @staticmethod
    def _compute_groundedness(response: RuntimeResponse) -> float:
        if not response.retrieved_passages:
            return 0.15
        evidence_blob = " ".join(p.text for p in response.retrieved_passages)
        evidence_tokens = set(tokenize_multilingual(evidence_blob))
        # Check numerical claims in answer against retrieved passages & tool outputs
        tool_blob = " ".join(str(t.result) for t in response.tool_invocations if t.success)
        allowed_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", f"{evidence_blob} {tool_blob}"))
        # Exclude page numbers from citations
        ans_no_cite = CITATION_REGEX.sub("", response.answer)
        ans_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", ans_no_cite))
        if ans_numbers:
            supported_nums = len(ans_numbers.intersection(allowed_numbers))
            num_ground = supported_nums / len(ans_numbers)
        else:
            num_ground = 0.9

        ans_tokens = [t for t in tokenize_multilingual(ans_no_cite) if len(t) > 3 and t.isascii()]
        if ans_tokens:
            lex_ground = sum(1 for t in ans_tokens if t in evidence_tokens) / len(ans_tokens)
            # Hindi answers translating English passages have fewer ASCII overlap tokens; rely more on num_ground + retrieval score
            top_ret = response.retrieved_passages[0].relevance_score
            score = max(0.5 * num_ground + 0.5 * min(1.0, lex_ground * 1.45), 0.55 * num_ground + 0.45 * min(1.0, top_ret * 1.9))
        else:
            top_ret = response.retrieved_passages[0].relevance_score
            score = 0.55 * num_ground + 0.45 * min(1.0, top_ret * 2.0)
        return round(min(1.0, max(0.15, score)), 3)

    @staticmethod
    def _score_language_consistency(expected_lang: LanguageCode, answer: str) -> float:
        detected = detect_language(answer)
        if expected_lang == LanguageCode.EN:
            return 1.0 if detected in {LanguageCode.EN, LanguageCode.CODE_MIXED} else 0.55
        if expected_lang == LanguageCode.HI:
            if detected == LanguageCode.HI:
                return 1.0
            if detected == LanguageCode.CODE_MIXED:
                return 0.88  # Expected when English source citations/part codes are preserved verbatim
            return 0.35
        if expected_lang == LanguageCode.CODE_MIXED:
            if detected in {LanguageCode.CODE_MIXED, LanguageCode.HI}:
                return 1.0
            return 0.65
        return 0.9

    @staticmethod
    def _classify_primary_failure(
        case: EvalCase,
        response: RuntimeResponse,
        passed: bool,
        refusal_accuracy: float,
        groundedness: float,
        factual_correctness: float,
        citation_correctness: float,
    ) -> FailureCategory:
        if passed:
            return FailureCategory.NONE
        if refusal_accuracy < 0.9:
            return FailureCategory.WRONG_REFUSAL
        if case.expected_source_documents:
            ret_docs = {p.filename for p in response.retrieved_passages}
            if not any(d in ret_docs for d in case.expected_source_documents):
                return FailureCategory.RETRIEVAL_MISS
        if groundedness < 0.65:
            return FailureCategory.HALLUCINATION
        if factual_correctness < 0.65 and response.retrieved_passages:
            top_score = response.retrieved_passages[0].relevance_score
            if top_score < 0.25:
                return FailureCategory.RETRIEVAL_MISS
        if citation_correctness < 0.7:
            return FailureCategory.PROMPT_DEFECT
        return FailureCategory.PROMPT_DEFECT

    @staticmethod
    def aggregate_scorecard(
        case_scores: list[CaseScore],
        iteration: int,
        label: str,
        execution_mode: ExecutionMode,
    ) -> EvaluationScorecard:
        total = len(case_scores)
        if total == 0:
            return EvaluationScorecard(
                iteration=iteration,
                label=label,
                execution_mode=execution_mode,
                total_cases=0,
                passed_cases=0,
                failed_cases=0,
                overall_score=0.0,
                groundedness_avg=0.0,
                correctness_avg=0.0,
                citation_avg=0.0,
                refusal_avg=0.0,
                contract_avg=0.0,
                language_avg=0.0,
            )

        passed = sum(1 for c in case_scores if c.passed)
        failed = total - passed

        cat_scores: dict[str, list[float]] = {}
        lang_scores: dict[str, list[float]] = {}
        fail_counts: dict[str, int] = {}

        for c in case_scores:
            cat_scores.setdefault(c.category.value, []).append(c.overall_score)
            lang_scores.setdefault(c.language.value, []).append(c.overall_score)
            if not c.passed and c.failure_category != FailureCategory.NONE:
                fail_counts[c.failure_category.value] = fail_counts.get(c.failure_category.value, 0) + 1

        return EvaluationScorecard(
            iteration=iteration,
            label=label,
            execution_mode=execution_mode,
            total_cases=total,
            passed_cases=passed,
            failed_cases=failed,
            overall_score=round(mean(c.overall_score for c in case_scores), 3),
            groundedness_avg=round(mean(c.groundedness for c in case_scores), 3),
            correctness_avg=round(mean(c.factual_correctness for c in case_scores), 3),
            citation_avg=round(mean(c.citation_correctness for c in case_scores), 3),
            refusal_avg=round(mean(c.refusal_accuracy for c in case_scores), 3),
            contract_avg=round(mean(c.output_contract_compliance for c in case_scores), 3),
            language_avg=round(mean(c.language_consistency for c in case_scores), 3),
            category_scores={k: round(mean(v), 3) for k, v in cat_scores.items()},
            language_scores={k: round(mean(v), 3) for k, v in lang_scores.items()},
            failure_breakdown=fail_counts,
            avg_latency_ms=round(mean(c.latency_ms for c in case_scores), 2),
            case_scores=case_scores,
        )
