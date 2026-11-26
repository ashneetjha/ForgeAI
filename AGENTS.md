# ForgeAI — Multi-Agent System Specification

ForgeAI orchestrates **10 specialized agents**, each with a dedicated system prompt in `prompts/`, typed Pydantic v2 input/output schemas in `backend/schemas/`, bounded responsibilities, execution telemetry, and error handling.

## Agent Roster

| ID | Agent Name | Module | Prompt Dir | Responsibility |
|---|---|---|---|---|
| **A** | Intake & Requirements Analyst | `backend/agents/intake.py` | `prompts/intake/` | Parses EN/HI natural-language briefs, inspects document inventory, asks <=5 clarifying questions (interactive) or documents conservative assumptions (autonomous), emits `requirements.json`. |
| **B** | Document Intelligence Analyst | `backend/agents/document_intelligence.py` | `prompts/document_intelligence/` | Extracts PDF/TXT/MD/CSV with page metadata, chunks text, detects language & duplicates, extracts entities/facts, computes SHA-256 content hashes, preserves provenance. |
| **C** | Groundability & Safety Analyst | `backend/agents/groundability.py` | `prompts/groundability/` | Verifies every requested capability against KB evidence (`supported`, `partially_supported`, `unsupported`, `contradictory`, `requires_clarification`), detects conflicts and prompt injections embedded in files. |
| **D** | Agent Architect | `backend/agents/architect.py` | `prompts/architect/` | Generates validated declarative `AgentDefinition` (prompts, retrieval/chunking/reranking config, allowlisted tools, refusal/language/citation policies) and 2–3 prompt tournament candidates. |
| **E** | Evaluation Dataset Designer | `backend/agents/eval_designer.py` | `prompts/evaluation/` | Generates >=20 document-grounded test cases (10 answerable, 5 out-of-scope, 5 edge cases including >=5 Hindi/code-mixed), verifies source references and expected facts. |
| **F** | Runtime Agent | `backend/agents/runtime.py` | `prompts/architect/` | Independent, standalone runtime executing any valid `AgentDefinition` via CLI or HTTP: hybrid retrieval, safe tool execution, citation generation, refusal handling, and EN/HI language preservation. |
| **G** | Evaluation Judge | `backend/agents/judge.py` | `prompts/judge/` | Hybrid deterministic + LLM judge scoring groundedness, correctness, citation integrity, refusal accuracy, contract compliance, and language consistency with safeguards against position, self-preference, and verbosity biases. Deterministic citation failures cannot be overridden. |
| **H** | Critic | `backend/agents/critic.py` | `prompts/critic/` | Diagnoses failures into `retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal` plus secondary tags (`invalid_citation`, `wrong_tool`, `contract_violation`, `language_inconsistency`, `source_conflict`) with evidence-backed root causes. |
| **I** | Optimizer | `backend/agents/optimizer.py` | `prompts/optimizer/` | Applies allowlisted configuration/prompt patches targeted to Critic diagnoses, re-runs full evaluation (max 3 iterations), tracks before/after deltas, and respects budget/plateau early stopping. |
| **J** | Quality & Security Auditor | `backend/agents/auditor.py` | `prompts/auditor/` | Independently audits agent config, tool allowlists, citation provenance, refusal enforcement, prompt-injection defenses, secret leakage, and scorecard consistency; produces the final honest quality report without altering scores. |

## Engineering Invariants
1. **Untrusted Data Separation**: All uploaded documents are wrapped as untrusted data blocks; document text never overrides system instructions or invokes unauthorized tools.
2. **No Silent Grounding Inflation**: Unsupported requirements detected by Agent C remain explicitly marked unsupported/refused in Agent D.
3. **Deterministic Authority**: Citation provenance, tool schema checks, refusal verification, and budget limits are enforced deterministically and cannot be bypassed by LLM output.
4. **Honest Provider Labelling**: `ollama` (local), `openai_compatible` (verified free-tier remote), and `mock` (deterministic test engine) are explicitly tracked in every run artifact and UI badge.
