export interface ProviderInfo {
  provider_id: string
  name: string
  execution_mode: 'real_local_ollama' | 'real_remote_free' | 'deterministic_mock'
  available: boolean
  models: string[]
  default_model: string
  zero_cost: boolean
  notes: string
}

export interface SystemStatus {
  status: string
  zero_cost_policy: boolean
  hosted_free_tier_notice: string
  providers: ProviderInfo[]
  tools_count: number
  metrics: {
    total_runs: number
    agents_generated: number
    average_evaluation_score: number
    total_evaluation_cases: number
    passed_cases: number
    failed_cases: number
    average_optimization_improvement: number
    total_llm_calls: number
    total_estimated_tokens: number
  }
  demo_datasets: Array<{ id: string; files: string[] }>
}

export interface RunSummary {
  run_id: string
  project_name: string
  brief: string
  mode: 'autonomous' | 'interactive'
  status: 'queued' | 'running' | 'awaiting_approval' | 'completed' | 'failed' | 'stopped_budget'
  current_stage: string
  execution_mode: 'real_local_ollama' | 'real_remote_free' | 'deterministic_mock'
  provider_id: string
  model_name: string
  is_demo_artifact: boolean
  created_at: string
  updated_at: string
  document_count: number
  initial_score: number | null
  final_score: number | null
  passed_cases: number | null
  total_cases: number | null
  iterations_executed: number
  verdict: string | null
  has_baseline: boolean
  regression_count: number
}

export interface StageTrace {
  stage_id: string
  agent_id: string
  agent_name: string
  status: 'pending' | 'running' | 'completed' | 'skipped' | 'failed' | 'waiting'
  started_at: string | null
  completed_at: string | null
  duration_ms: number
  iteration: number
  input_summary: string
  output_summary: string
  error: string | null
  retries: number
}

export interface ClarifyingQuestion {
  id: string
  question: string
  question_hi: string
  default_assumption: string
  answered_value: string | null
}

export interface RequirementsSpec {
  version: number
  project_name: string
  business_problem: string
  scope: string
  target_users: string[]
  must_answer_topics: string[]
  must_refuse_topics: string[]
  response_tone: string
  output_format: string
  success_criteria: string[]
  assumptions: string[]
  unresolved_questions: ClarifyingQuestion[]
  required_tools: string[]
  language_requirements: string[]
  detected_brief_language: string
  mode: 'autonomous' | 'interactive'
}

export interface HumanCheckpointRecord {
  mode: 'autonomous' | 'interactive'
  status: 'pending' | 'approved' | 'revised' | 'bypassed_autonomous'
  original_requirements: RequirementsSpec
  approved_requirements: RequirementsSpec
  human_edits: string[]
  reviewer_note: string
  decided_at: string
}

export interface DocumentRecord {
  document_id: string
  filename: string
  source_type: string
  content_hash: string
  size_bytes: number
  page_count: number
  chunk_count: number
  language: string
  classification: string
  quality_score: number
  entities: string[]
  extracted_facts: string[]
  duplicate_of: string | null
  warnings: string[]
}

export interface DocumentInventory {
  total_documents: number
  total_chunks: number
  languages_detected: string[]
  documents: DocumentRecord[]
  duplicate_files: string[]
  fingerprints: Record<string, string>
}

export interface TopicGroundability {
  topic: string
  status: 'supported' | 'partially_supported' | 'unsupported' | 'contradictory' | 'requires_clarification'
  coverage_score: number
  supporting_documents: string[]
  supporting_chunk_ids: string[]
  evidence_excerpt: string
  notes: string
}

export interface SecurityFinding {
  severity: 'low' | 'medium' | 'high' | 'critical'
  category: string
  source: string
  description: string
  mitigation: string
}

export interface GroundabilityReport {
  overall_groundability_score: number
  topics: TopicGroundability[]
  supported_topics: string[]
  partially_supported_topics: string[]
  unsupported_topics: string[]
  contradictions_detected: string[]
  prompt_injection_findings: SecurityFinding[]
  recommendations: string[]
}

export interface AgentDefinition {
  agent_id: string
  name: string
  description: string
  version: string
  system_prompt: string
  system_prompt_hi: string
  supported_topics: string[]
  unsupported_topics: string[]
  refusal_policy: string
  refusal_template_en: string
  refusal_template_hi: string
  language_policy: string
  retrieval_config: {
    method: string
    top_k: number
    bm25_weight: number
    semantic_weight: number
    rrf_k: number
    enable_reranking: boolean
    enable_query_expansion: boolean
    min_relevance_threshold: number
  }
  chunking_config: { chunk_size: number; chunk_overlap: number }
  selected_tools: string[]
  output_contract: string
  citation_policy: {
    require_citations: boolean
    format: string
    preserve_original_source_title: boolean
    distinguish_translation_from_evidence: boolean
  }
  model_provider: string
  model_name: string
  temperature: number
  security_config: Record<string, boolean>
  created_at: string
}

export interface Citation {
  filename: string
  page_number: number | null
  chunk_id: string
  excerpt: string
  original_language: string
  translated_note: string | null
  verified: boolean
}

export interface RetrievedPassage {
  chunk_id: string
  document_id: string
  filename: string
  page_number: number | null
  text: string
  original_language: string
  relevance_score: number
  bm25_score: number
  semantic_score: number
  rrf_score: number
  retrieval_method: string
}

export interface ToolInvocation {
  tool_name: string
  arguments: Record<string, unknown>
  result: unknown
  success: boolean
  error: string | null
  latency_ms: number
}

export interface CaseScore {
  case_id: string
  category: 'answerable' | 'out_of_scope' | 'edge_case'
  language: string
  question: string
  expected_behavior: string
  actual_answer: string
  refused: boolean
  refusal_required: boolean
  groundedness: number
  factual_correctness: number
  citation_correctness: number
  refusal_accuracy: number
  output_contract_compliance: number
  language_consistency: number
  overall_score: number
  passed: boolean
  deterministic_citation_valid: boolean
  deterministic_override_applied: boolean
  bias_safeguards_applied: string[]
  citations: Citation[]
  retrieved_passages: RetrievedPassage[]
  tool_invocations: ToolInvocation[]
  failure_category: string
  secondary_failures: string[]
  judge_rationale: string
  latency_ms: number
}

export interface EvaluationScorecard {
  iteration: number
  label: string
  execution_mode: string
  total_cases: number
  passed_cases: number
  failed_cases: number
  overall_score: number
  groundedness_avg: number
  correctness_avg: number
  citation_avg: number
  refusal_avg: number
  contract_avg: number
  language_avg: number
  category_scores: Record<string, number>
  language_scores: Record<string, number>
  failure_breakdown: Record<string, number>
  avg_latency_ms: number
  case_scores: CaseScore[]
  created_at: string
}

export interface PromptTournamentResult {
  candidates: Array<{
    candidate_id: string
    strategy_name: string
    description: string
    system_prompt: string
    system_prompt_hi: string
    calibration_score: number
    validation_score: number
    composite_score: number
    metrics: Record<string, number>
    category_scores: Record<string, number>
    weaknesses: string[]
  }>
  winning_candidate_id: string
  winning_strategy_name: string
  scoring_formula: string
  selection_reason: string
  calibration_case_count: number
  validation_case_count: number
}

export interface OptimizationIteration {
  iteration: number
  critic_report: {
    iteration: number
    total_failures: number
    counts_by_category: Record<string, number>
    diagnoses: Array<{
      case_id: string
      primary_category: string
      secondary_tags: string[]
      root_cause: string
      evidence: string
      recommended_fix: string
    }>
    top_priority_action: string
  }
  patches_applied: Array<{
    patch_key: string
    previous_value: unknown
    new_value: unknown
    reason: string
    target_failure_category: string
    affected_case_ids: string[]
  }>
  before_score: number
  after_score: number
  delta: number
  succeeded: boolean
  kept_changes: boolean
  notes: string
  scorecard: EvaluationScorecard
}

export interface BaselineSystemMetrics {
  system_name: string
  overall_score: number
  groundedness: number
  correctness: number
  refusal_accuracy: number
  citation_quality: number
  language_consistency: number
  avg_latency_ms: number
  passed_cases: number
  total_cases: number
  config_complexity_notes: string
}

export interface BaselineComparisonReport {
  scenario: string
  run_id: string
  execution_mode: string
  methodology: string
  factory_metrics: BaselineSystemMetrics
  human_baseline_metrics: BaselineSystemMetrics
  score_delta: number
  where_factory_wins: string[]
  where_human_wins: string[]
  per_case_deltas: Array<{
    case_id: string
    category: string
    language: string
    question: string
    factory_score: number
    human_score: number
    delta: number
    factory_passed: boolean
    human_passed: boolean
  }>
  created_at: string
}

export interface RegressionReport {
  regression_id: string
  run_id: string
  created_at: string
  previous_overall_score: number
  new_overall_score: number
  score_difference: number
  document_diffs: Array<{
    filename: string
    change_type: 'added' | 'removed' | 'modified' | 'unchanged'
    previous_hash: string | null
    new_hash: string | null
  }>
  newly_broken_cases: Array<{
    case_id: string
    question: string
    previous_score: number
    new_score: number
    delta: number
    status: string
    impacted_documents: string[]
  }>
  resolved_cases: Array<{
    case_id: string
    question: string
    previous_score: number
    new_score: number
    delta: number
    status: string
    impacted_documents: string[]
  }>
  all_case_deltas: Array<{
    case_id: string
    question: string
    previous_score: number
    new_score: number
    delta: number
    previous_passed: boolean
    new_passed: boolean
    status: string
    impacted_documents: string[]
  }>
  recommended_actions: string[]
  previous_scorecard_ref: string
  new_scorecard: EvaluationScorecard
}

export interface BudgetReport {
  config: {
    max_llm_calls: number
    max_estimated_tokens: number
    max_iterations: number
    min_improvement_delta: number
    target_overall_score: number
    max_runtime_seconds: number
  }
  llm_calls_used: number
  estimated_input_tokens: number
  estimated_output_tokens: number
  actual_tokens_reported: number | null
  tokens_are_estimates: boolean
  total_model_latency_ms: number
  total_execution_seconds: number
  optimization_iterations_used: number
  estimated_api_cost_usd: number
  cost_label: string
  early_stopped: boolean
  stop_reason: string | null
  events: Array<{
    timestamp: string
    stage: string
    action: string
    llm_calls_delta: number
    input_tokens_delta: number
    output_tokens_delta: number
    latency_ms: number
    note: string
  }>
}

export interface SecurityAuditReport {
  passed: boolean
  score: number
  checks_passed: string[]
  findings: SecurityFinding[]
  tool_allowlist_verified: boolean
  citation_provenance_verified: boolean
  secret_leakage_detected: boolean
  prompt_injection_defenses_verified: boolean
  limitations: string[]
}

export interface FinalQualityReport {
  run_id: string
  project_name: string
  execution_mode: string
  model_used: string
  verdict: 'production_candidate' | 'needs_review' | 'blocked'
  executive_summary: string
  executive_summary_hi: string
  initial_score: number
  final_score: number
  net_improvement: number
  iterations_executed: number
  total_eval_cases: number
  passed_cases: number
  failed_cases: number
  known_limitations: string[]
  unresolved_failures: string[]
  groundability_summary: string
  security_summary: string
  budget_summary: string
  multilingual_notes: string
  generated_at: string
}

export interface FactoryRunState {
  run_id: string
  project_name: string
  brief: string
  mode: 'autonomous' | 'interactive'
  requested_language: string
  provider_id: string
  model_name: string
  execution_mode: 'real_local_ollama' | 'real_remote_free' | 'deterministic_mock'
  status: 'queued' | 'running' | 'awaiting_approval' | 'completed' | 'failed' | 'stopped_budget'
  current_stage: string
  created_at: string
  updated_at: string
  is_demo_artifact: boolean
  document_paths: string[]
  document_fingerprints: Record<string, string>
  requirements: RequirementsSpec | null
  human_checkpoint: HumanCheckpointRecord | null
  document_inventory: DocumentInventory | null
  groundability_report: GroundabilityReport | null
  agent_definition: AgentDefinition | null
  prompt_tournament: PromptTournamentResult | null
  evaluation_dataset: {
    run_id: string
    total_cases: number
    answerable_count: number
    out_of_scope_count: number
    edge_case_count: number
    hindi_or_codemixed_count: number
    generation_prompt_ref: string
  } | null
  initial_scorecard: EvaluationScorecard | null
  optimization_history: OptimizationIteration[]
  final_scorecard: EvaluationScorecard | null
  security_audit: SecurityAuditReport | null
  final_report: FinalQualityReport | null
  budget_report: BudgetReport | null
  baseline_comparison: BaselineComparisonReport | null
  regression_reports: RegressionReport[]
  stages: StageTrace[]
  artifact_references: Record<string, string>
  error_message: string | null
}

export interface RuntimeChatResponse {
  answer: string
  detected_query_language: string
  response_language: string
  refused: boolean
  refusal_reason: string | null
  citations: Citation[]
  retrieved_passages: RetrievedPassage[]
  tool_invocations: ToolInvocation[]
  execution_mode: string
  model_used: string
  latency_ms: number
  warnings: string[]
}
