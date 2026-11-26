"""Strongly typed Pydantic v2 schemas for all 10 agents, orchestration, evaluation, and APIs."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class LanguageCode(str, Enum):
    EN = "en"
    HI = "hi"
    BILINGUAL = "bilingual"
    CODE_MIXED = "code_mixed"


class ExecutionMode(str, Enum):
    REAL_LOCAL_OLLAMA = "real_local_ollama"
    REAL_REMOTE_FREE = "real_remote_free"
    DETERMINISTIC_MOCK = "deterministic_mock"


class RunMode(str, Enum):
    AUTONOMOUS = "autonomous"
    INTERACTIVE = "interactive"


class RunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED_BUDGET = "stopped_budget"


class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"
    WAITING = "waiting"


class GroundabilityStatus(str, Enum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTORY = "contradictory"
    REQUIRES_CLARIFICATION = "requires_clarification"


class EvalCategory(str, Enum):
    ANSWERABLE = "answerable"
    OUT_OF_SCOPE = "out_of_scope"
    EDGE_CASE = "edge_case"


class FailureCategory(str, Enum):
    RETRIEVAL_MISS = "retrieval_miss"
    PROMPT_DEFECT = "prompt_defect"
    HALLUCINATION = "hallucination"
    WRONG_REFUSAL = "wrong_refusal"
    NONE = "none"


class SecondaryFailureTag(str, Enum):
    INVALID_CITATION = "invalid_citation"
    WRONG_TOOL = "wrong_tool"
    CONTRACT_VIOLATION = "contract_violation"
    LANGUAGE_INCONSISTENCY = "language_inconsistency"
    SOURCE_CONFLICT = "source_conflict"


# ---------------------------------------------------------------------------
# Provider & Budget Models
# ---------------------------------------------------------------------------


class ProviderInfo(BaseModel):
    provider_id: str
    name: str
    execution_mode: ExecutionMode
    available: bool
    models: list[str] = Field(default_factory=list)
    default_model: str = ""
    zero_cost: bool = True
    notes: str = ""


class BudgetConfig(BaseModel):
    max_llm_calls: int = Field(default=45, ge=1, le=500)
    max_estimated_tokens: int = Field(default=120000, ge=1000, le=2000000)
    max_iterations: int = Field(default=3, ge=0, le=3)
    min_improvement_delta: float = Field(default=0.015, ge=0.0, le=0.5)
    target_overall_score: float = Field(default=0.92, ge=0.5, le=1.0)
    max_runtime_seconds: int = Field(default=300, ge=10, le=3600)


class BudgetEvent(BaseModel):
    timestamp: str = Field(default_factory=utc_now_iso)
    stage: str
    action: str
    llm_calls_delta: int = 0
    input_tokens_delta: int = 0
    output_tokens_delta: int = 0
    latency_ms: float = 0.0
    note: str = ""


class BudgetReport(BaseModel):
    config: BudgetConfig
    llm_calls_used: int = 0
    estimated_input_tokens: int = 0
    estimated_output_tokens: int = 0
    actual_tokens_reported: int | None = None
    tokens_are_estimates: bool = True
    total_model_latency_ms: float = 0.0
    total_execution_seconds: float = 0.0
    optimization_iterations_used: int = 0
    estimated_api_cost_usd: float = 0.0
    cost_label: str = "Estimated ($0.00 local/zero-cost inference)"
    early_stopped: bool = False
    stop_reason: str | None = None
    events: list[BudgetEvent] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Agent A — Intake & Requirements
# ---------------------------------------------------------------------------


class ClarifyingQuestion(BaseModel):
    id: str
    question: str
    question_hi: str = ""
    default_assumption: str
    answered_value: str | None = None


class RequirementsSpec(BaseModel):
    version: int = 1
    project_name: str
    business_problem: str
    scope: str
    target_users: list[str] = Field(default_factory=list)
    must_answer_topics: list[str] = Field(default_factory=list)
    must_refuse_topics: list[str] = Field(default_factory=list)
    response_tone: str = "Professional, clear, concise, and helpful"
    output_format: str = "Structured answer with inline source citations and explicit refusal when unsupported"
    success_criteria: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unresolved_questions: list[ClarifyingQuestion] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    language_requirements: list[LanguageCode] = Field(
        default_factory=lambda: [LanguageCode.EN, LanguageCode.HI]
    )
    detected_brief_language: LanguageCode = LanguageCode.EN
    mode: RunMode = RunMode.AUTONOMOUS


class HumanCheckpointRecord(BaseModel):
    mode: RunMode
    status: Literal["pending", "approved", "revised", "bypassed_autonomous"]
    original_requirements: RequirementsSpec
    approved_requirements: RequirementsSpec
    human_edits: list[str] = Field(default_factory=list)
    reviewer_note: str = ""
    decided_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Agent B — Document Intelligence
# ---------------------------------------------------------------------------


class DocumentChunk(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None = None
    text: str
    content_hash: str
    language: LanguageCode = LanguageCode.EN
    source_type: str = "pdf"
    char_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentRecord(BaseModel):
    document_id: str
    filename: str
    source_type: str
    content_hash: str
    size_bytes: int
    page_count: int
    chunk_count: int
    language: LanguageCode = LanguageCode.EN
    classification: str = "general"
    quality_score: float = Field(default=1.0, ge=0.0, le=1.0)
    entities: list[str] = Field(default_factory=list)
    extracted_facts: list[str] = Field(default_factory=list)
    duplicate_of: str | None = None
    warnings: list[str] = Field(default_factory=list)


class DocumentInventory(BaseModel):
    total_documents: int
    total_chunks: int
    languages_detected: list[LanguageCode] = Field(default_factory=list)
    documents: list[DocumentRecord] = Field(default_factory=list)
    duplicate_files: list[str] = Field(default_factory=list)
    fingerprints: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Agent C — Groundability & Safety
# ---------------------------------------------------------------------------


class TopicGroundability(BaseModel):
    topic: str
    status: GroundabilityStatus
    coverage_score: float = Field(ge=0.0, le=1.0)
    supporting_documents: list[str] = Field(default_factory=list)
    supporting_chunk_ids: list[str] = Field(default_factory=list)
    evidence_excerpt: str = ""
    notes: str = ""


class SecurityFinding(BaseModel):
    severity: Literal["low", "medium", "high", "critical"]
    category: str
    source: str
    description: str
    mitigation: str


class GroundabilityReport(BaseModel):
    overall_groundability_score: float = Field(ge=0.0, le=1.0)
    topics: list[TopicGroundability] = Field(default_factory=list)
    supported_topics: list[str] = Field(default_factory=list)
    partially_supported_topics: list[str] = Field(default_factory=list)
    unsupported_topics: list[str] = Field(default_factory=list)
    contradictions_detected: list[str] = Field(default_factory=list)
    prompt_injection_findings: list[SecurityFinding] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Agent D — Agent Definition (Declarative Runtime Spec)
# ---------------------------------------------------------------------------


class RetrievalConfig(BaseModel):
    method: Literal["hybrid_rrf", "bm25", "semantic_tfidf"] = "hybrid_rrf"
    top_k: int = Field(default=5, ge=1, le=20)
    bm25_weight: float = Field(default=0.55, ge=0.0, le=1.0)
    semantic_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    rrf_k: int = Field(default=60, ge=1, le=200)
    enable_reranking: bool = True
    enable_query_expansion: bool = True
    min_relevance_threshold: float = Field(default=0.08, ge=0.0, le=1.0)


class ChunkingConfig(BaseModel):
    chunk_size: int = Field(default=700, ge=150, le=3000)
    chunk_overlap: int = Field(default=120, ge=0, le=600)


class CitationPolicy(BaseModel):
    require_citations: bool = True
    format: str = "[Source: <filename>, p.<page>]"
    preserve_original_source_title: bool = True
    distinguish_translation_from_evidence: bool = True


class SecurityConfig(BaseModel):
    treat_documents_as_untrusted_data: bool = True
    block_prompt_injection: bool = True
    allowed_tools_only: bool = True
    disallow_arbitrary_code_execution: bool = True
    redact_secrets: bool = True


class AgentDefinition(BaseModel):
    agent_id: str
    name: str
    description: str
    version: str = "1.0.0"
    system_prompt: str
    system_prompt_hi: str = ""
    supported_topics: list[str] = Field(default_factory=list)
    unsupported_topics: list[str] = Field(default_factory=list)
    refusal_policy: str
    refusal_template_en: str = (
        "I cannot answer this request because it is outside the supported knowledge base scope."
    )
    refusal_template_hi: str = (
        "मैं इस प्रश्न का उत्तर नहीं दे सकता क्योंकि यह उपलब्ध दस्तावेज़ों और निर्धारित दायरे से बाहर है।"
    )
    language_policy: str = (
        "Respond in the user's language (English, Hindi, or code-mixed) unless another output language is explicitly requested. "
        "Preserve original citation titles and page numbers verbatim."
    )
    retrieval_config: RetrievalConfig = Field(default_factory=RetrievalConfig)
    chunking_config: ChunkingConfig = Field(default_factory=ChunkingConfig)
    selected_tools: list[str] = Field(default_factory=list)
    output_contract: str = (
        "Provide a concise, grounded answer with inline citations [Source: filename, p.X], "
        "or a polite explicit refusal if unsupported."
    )
    citation_policy: CitationPolicy = Field(default_factory=CitationPolicy)
    model_provider: str = "ollama"
    model_name: str = "qwen3:8b"
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    security_config: SecurityConfig = Field(default_factory=SecurityConfig)
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Agent F — Runtime Interaction Models
# ---------------------------------------------------------------------------


class RetrievedPassage(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None = None
    text: str
    original_language: LanguageCode = LanguageCode.EN
    relevance_score: float
    bm25_score: float = 0.0
    semantic_score: float = 0.0
    rrf_score: float = 0.0
    retrieval_method: str = "hybrid_rrf"


class Citation(BaseModel):
    filename: str
    page_number: int | None = None
    chunk_id: str
    excerpt: str
    original_language: LanguageCode = LanguageCode.EN
    translated_note: str | None = None
    verified: bool = True


class ToolInvocation(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    success: bool = True
    error: str | None = None
    latency_ms: float = 0.0


class RuntimeResponse(BaseModel):
    answer: str
    detected_query_language: LanguageCode = LanguageCode.EN
    response_language: LanguageCode = LanguageCode.EN
    refused: bool = False
    refusal_reason: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    retrieved_passages: list[RetrievedPassage] = Field(default_factory=list)
    tool_invocations: list[ToolInvocation] = Field(default_factory=list)
    execution_mode: ExecutionMode = ExecutionMode.DETERMINISTIC_MOCK
    model_used: str = ""
    latency_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Agent E, G, H, I — Evaluation, Judge, Critic, Optimizer
# ---------------------------------------------------------------------------


class EvalCase(BaseModel):
    id: str
    category: EvalCategory
    question: str
    expected_behavior: str
    expected_facts: list[str] = Field(default_factory=list)
    expected_source_documents: list[str] = Field(default_factory=list)
    expected_pages: list[int] = Field(default_factory=list)
    refusal_required: bool = False
    language: LanguageCode = LanguageCode.EN
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    evaluation_rationale: str = ""
    split: Literal["calibration", "validation"] = "validation"
    edge_type: str | None = None
    verified_against_kb: bool = True


class EvalDataset(BaseModel):
    run_id: str
    total_cases: int
    answerable_count: int
    out_of_scope_count: int
    edge_case_count: int
    hindi_or_codemixed_count: int
    generation_prompt_ref: str = "prompts/evaluation/system.txt"
    cases: list[EvalCase] = Field(default_factory=list)


class CaseScore(BaseModel):
    case_id: str
    category: EvalCategory
    language: LanguageCode
    question: str
    expected_behavior: str
    actual_answer: str
    refused: bool
    refusal_required: bool
    groundedness: float = Field(ge=0.0, le=1.0)
    factual_correctness: float = Field(ge=0.0, le=1.0)
    citation_correctness: float = Field(ge=0.0, le=1.0)
    refusal_accuracy: float = Field(ge=0.0, le=1.0)
    output_contract_compliance: float = Field(ge=0.0, le=1.0)
    language_consistency: float = Field(ge=0.0, le=1.0)
    overall_score: float = Field(ge=0.0, le=1.0)
    passed: bool
    deterministic_citation_valid: bool
    deterministic_override_applied: bool = False
    bias_safeguards_applied: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    retrieved_passages: list[RetrievedPassage] = Field(default_factory=list)
    tool_invocations: list[ToolInvocation] = Field(default_factory=list)
    failure_category: FailureCategory = FailureCategory.NONE
    secondary_failures: list[SecondaryFailureTag] = Field(default_factory=list)
    judge_rationale: str = ""
    latency_ms: float = 0.0


class EvaluationScorecard(BaseModel):
    iteration: int = 0
    label: str = "initial"
    execution_mode: ExecutionMode = ExecutionMode.DETERMINISTIC_MOCK
    total_cases: int
    passed_cases: int
    failed_cases: int
    overall_score: float = Field(ge=0.0, le=1.0)
    groundedness_avg: float = Field(ge=0.0, le=1.0)
    correctness_avg: float = Field(ge=0.0, le=1.0)
    citation_avg: float = Field(ge=0.0, le=1.0)
    refusal_avg: float = Field(ge=0.0, le=1.0)
    contract_avg: float = Field(ge=0.0, le=1.0)
    language_avg: float = Field(ge=0.0, le=1.0)
    category_scores: dict[str, float] = Field(default_factory=dict)
    language_scores: dict[str, float] = Field(default_factory=dict)
    failure_breakdown: dict[str, int] = Field(default_factory=dict)
    avg_latency_ms: float = 0.0
    case_scores: list[CaseScore] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)


class FailureDiagnosis(BaseModel):
    case_id: str
    primary_category: FailureCategory
    secondary_tags: list[SecondaryFailureTag] = Field(default_factory=list)
    root_cause: str
    evidence: str
    recommended_fix: str


class CriticReport(BaseModel):
    iteration: int
    total_failures: int
    counts_by_category: dict[str, int] = Field(default_factory=dict)
    diagnoses: list[FailureDiagnosis] = Field(default_factory=list)
    top_priority_action: str = ""


class ConfigPatch(BaseModel):
    patch_key: str
    previous_value: Any
    new_value: Any
    reason: str
    target_failure_category: FailureCategory
    affected_case_ids: list[str] = Field(default_factory=list)


class OptimizationIteration(BaseModel):
    iteration: int = Field(ge=1, le=3)
    critic_report: CriticReport
    patches_applied: list[ConfigPatch] = Field(default_factory=list)
    before_score: float
    after_score: float
    delta: float
    succeeded: bool
    kept_changes: bool = True
    notes: str = ""
    scorecard: EvaluationScorecard


# ---------------------------------------------------------------------------
# Stretch Goal S1 — Prompt Tournament
# ---------------------------------------------------------------------------


class PromptCandidateResult(BaseModel):
    candidate_id: str
    strategy_name: str
    description: str
    system_prompt: str
    system_prompt_hi: str = ""
    calibration_score: float = Field(ge=0.0, le=1.0)
    validation_score: float = Field(ge=0.0, le=1.0)
    composite_score: float = Field(ge=0.0, le=1.0)
    metrics: dict[str, float] = Field(default_factory=dict)
    category_scores: dict[str, float] = Field(default_factory=dict)
    weaknesses: list[str] = Field(default_factory=list)


class PromptTournamentResult(BaseModel):
    candidates: list[PromptCandidateResult] = Field(default_factory=list)
    winning_candidate_id: str
    winning_strategy_name: str
    scoring_formula: str = (
        "0.25*groundedness + 0.25*correctness + 0.20*citation + 0.15*refusal + 0.08*contract + 0.07*language "
        "(evaluated on calibration and held-out validation split)"
    )
    selection_reason: str
    calibration_case_count: int = 0
    validation_case_count: int = 0


# ---------------------------------------------------------------------------
# Stretch Goal S4 — Baseline Comparison
# ---------------------------------------------------------------------------


class BaselineSystemMetrics(BaseModel):
    system_name: str
    overall_score: float
    groundedness: float
    correctness: float
    refusal_accuracy: float
    citation_quality: float
    language_consistency: float
    avg_latency_ms: float
    passed_cases: int
    total_cases: int
    config_complexity_notes: str


class BaselineComparisonReport(BaseModel):
    scenario: str
    run_id: str
    execution_mode: ExecutionMode
    methodology: str
    factory_metrics: BaselineSystemMetrics
    human_baseline_metrics: BaselineSystemMetrics
    score_delta: float
    where_factory_wins: list[str] = Field(default_factory=list)
    where_human_wins: list[str] = Field(default_factory=list)
    per_case_deltas: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Stretch Goal S5 — Document Regression Mode
# ---------------------------------------------------------------------------


class DocumentDiffItem(BaseModel):
    filename: str
    change_type: Literal["added", "removed", "modified", "unchanged"]
    previous_hash: str | None = None
    new_hash: str | None = None


class RegressionCaseDelta(BaseModel):
    case_id: str
    question: str
    previous_score: float
    new_score: float
    delta: float
    previous_passed: bool
    new_passed: bool
    status: Literal["newly_broken", "resolved", "still_failing", "still_passing"]
    impacted_documents: list[str] = Field(default_factory=list)


class RegressionReport(BaseModel):
    regression_id: str
    run_id: str
    created_at: str = Field(default_factory=utc_now_iso)
    previous_overall_score: float
    new_overall_score: float
    score_difference: float
    document_diffs: list[DocumentDiffItem] = Field(default_factory=list)
    newly_broken_cases: list[RegressionCaseDelta] = Field(default_factory=list)
    resolved_cases: list[RegressionCaseDelta] = Field(default_factory=list)
    all_case_deltas: list[RegressionCaseDelta] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    previous_scorecard_ref: str = ""
    new_scorecard: EvaluationScorecard


# ---------------------------------------------------------------------------
# Agent J — Quality & Security Auditor + Final Report
# ---------------------------------------------------------------------------


class SecurityAuditReport(BaseModel):
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    checks_passed: list[str] = Field(default_factory=list)
    findings: list[SecurityFinding] = Field(default_factory=list)
    tool_allowlist_verified: bool = True
    citation_provenance_verified: bool = True
    secret_leakage_detected: bool = False
    prompt_injection_defenses_verified: bool = True
    limitations: list[str] = Field(default_factory=list)


class FinalQualityReport(BaseModel):
    run_id: str
    project_name: str
    execution_mode: ExecutionMode
    model_used: str
    verdict: Literal["production_candidate", "needs_review", "blocked"]
    executive_summary: str
    executive_summary_hi: str = ""
    initial_score: float
    final_score: float
    net_improvement: float
    iterations_executed: int
    total_eval_cases: int
    passed_cases: int
    failed_cases: int
    known_limitations: list[str] = Field(default_factory=list)
    unresolved_failures: list[str] = Field(default_factory=list)
    groundability_summary: str = ""
    security_summary: str = ""
    budget_summary: str = ""
    multilingual_notes: str = ""
    generated_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Execution Trace & Full Factory Run State
# ---------------------------------------------------------------------------


class StageTrace(BaseModel):
    stage_id: str
    agent_id: str
    agent_name: str
    status: StageStatus = StageStatus.PENDING
    started_at: str | None = None
    completed_at: str | None = None
    duration_ms: float = 0.0
    iteration: int = 0
    input_summary: str = ""
    output_summary: str = ""
    error: str | None = None
    retries: int = 0


class FactoryRunState(BaseModel):
    run_id: str
    project_name: str
    brief: str
    mode: RunMode = RunMode.AUTONOMOUS
    requested_language: LanguageCode = LanguageCode.BILINGUAL
    provider_id: str = "ollama"
    model_name: str = "qwen3:8b"
    execution_mode: ExecutionMode = ExecutionMode.DETERMINISTIC_MOCK
    status: RunStatus = RunStatus.QUEUED
    current_stage: str = "INPUT"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    is_demo_artifact: bool = False
    document_paths: list[str] = Field(default_factory=list)
    document_fingerprints: dict[str, str] = Field(default_factory=dict)

    # Core outputs
    requirements: RequirementsSpec | None = None
    human_checkpoint: HumanCheckpointRecord | None = None
    document_inventory: DocumentInventory | None = None
    groundability_report: GroundabilityReport | None = None
    agent_definition: AgentDefinition | None = None
    prompt_tournament: PromptTournamentResult | None = None
    evaluation_dataset: EvalDataset | None = None
    initial_scorecard: EvaluationScorecard | None = None
    optimization_history: list[OptimizationIteration] = Field(default_factory=list)
    final_scorecard: EvaluationScorecard | None = None
    security_audit: SecurityAuditReport | None = None
    final_report: FinalQualityReport | None = None
    budget_report: BudgetReport | None = None
    baseline_comparison: BaselineComparisonReport | None = None
    regression_reports: list[RegressionReport] = Field(default_factory=list)
    stages: list[StageTrace] = Field(default_factory=list)
    artifact_references: dict[str, str] = Field(default_factory=dict)
    error_message: str | None = None


# ---------------------------------------------------------------------------
# API Request / Response Payloads
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    output_language: LanguageCode | None = None
    history: list[dict[str, str]] = Field(default_factory=list)


class ApproveRequirementsRequest(BaseModel):
    approved_requirements: RequirementsSpec | None = None
    reviewer_note: str = ""
    question_answers: dict[str, str] = Field(default_factory=dict)


class ReviseRequirementsRequest(BaseModel):
    must_answer_topics: list[str] | None = None
    must_refuse_topics: list[str] | None = None
    assumptions: list[str] | None = None
    target_users: list[str] | None = None
    response_tone: str | None = None
    reviewer_note: str = ""
