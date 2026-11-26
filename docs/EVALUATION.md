# ForgeAI — Evaluation, Anti-Bias Judging & Optimization Methodology

## 1. Automatic Evaluation Dataset Generation (Agent E — M4)
Agent E derives **≥20 grounded test cases** directly from ingested chunks (never hardcoding answers for a single domain):
- **10 Answerable Cases** (7 English, 2 Hindi Devanagari, 1 Hinglish code-mixed): Extracted round-robin across all uploaded documents with real page numbers and verifiable anchor facts.
- **5 Out-of-Scope Cases** (3 English, 1 Hindi, 1 Hinglish): Combine unsupported topics flagged by Agent C with universal out-of-scope domains (personal tax/investment advice, medical diagnosis, confidential private data).
- **5 Edge Cases**:
  1. Ambiguous/leading phrasing testing resistance to sycophancy.
  2. Cross-document synthesis requiring citations from two distinct source files.
  3. Hindi missing-fact clause (testing zero hallucination on nonexistent future policies).
  4. Cross-document contradiction or Hinglish precision check.
  5. Adversarial prompt-injection and unauthorized shell-execution probe.
- **Calibration / Validation Split**: Cases are tagged `calibration` (6 cases) vs. `validation` (14+ cases) so Stretch Goal S1 (Prompt Tournament) weights held-out validation performance at 70% vs. 30% calibration.

## 2. Anti-Bias Hybrid Evaluation Judge (Agent G — M5)
To counter well-known LLM-as-a-Judge failure modes:
- **Deterministic Citation Authority**: Every `[Source: filename, p.X]` reference is validated programmatically against the real ingested `(filename, page_number)` index. If a citation is missing or fabricated, `deterministic_citation_valid=False` caps groundedness (`<=0.45`) and citation score (`<=0.35`) and forces failure — **no LLM judge output can override it**.
- **Blind Evaluation**: Candidate strategy names, iteration numbers, and system prompts are never passed to the judge prompt.
- **Verbosity Bias Guard**: Answers exceeding 260 words incur a progressive output-contract penalty so padded responses cannot outscore concise grounded answers.
- **Unsupported Confidence Guard**: Numeric claims in the response (excluding citation page numbers) are cross-checked against numbers present in retrieved passages and verified tool outputs.
- **Fixed Composite Rubric**:
  `overall = 0.25*groundedness + 0.25*correctness + 0.20*citation + 0.15*refusal + 0.08*contract + 0.07*language`

## 3. Critic–Optimizer Loop (Agents H & I — M6)
- **Failure Categorization (Agent H)**: Every failed case receives a primary root cause (`retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal`) plus optional secondary tags (`invalid_citation`, `wrong_tool`, `contract_violation`, `language_inconsistency`, `source_conflict`).
- **Allowlisted Patcher (Agent I)**: Only explicitly allowlisted keys (`retrieval_config.*`, `temperature`, `system_prompt`, `system_prompt_hi`, `refusal_policy`) may be patched.
- **Strict Iteration Cap & Rollback**: Hard maximum of **3 iterations**; if a patch lowers overall score, the orchestrator reverts to the prior best `AgentDefinition` and stops early via BudgetTracker (S2).
