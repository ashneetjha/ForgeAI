# ForgeAI — Security Architecture & Honest Limitations

## Implemented Defenses
1. **Upload Validation (`backend/security/sanitizer.py`)**:
   - Strict extension allowlist (`.pdf`, `.txt`, `.md`, `.csv`), MIME validation, `%PDF` magic-byte verification for PDFs, 15 MB per-file cap, 20-file run cap, and path-traversal rejection (`..`, absolute paths, NUL bytes).
2. **Untrusted-Document Isolation & Prompt Injection Defense**:
   - Agent C scans all chunks for embedded prompt-injection patterns (`ignore previous instructions`, secret exfiltration, unauthorized tool calls, role hijacking).
   - Agent F wraps all retrieved chunks in `<UNTRUSTED_KNOWLEDGE_BASE_DATA>` fences, strips embedded injection strings, and blocks adversarial user queries before inference.
3. **Strict Tool Allowlisting & Safe Execution (`backend/tools/registry.py`)**:
   - Only 4 typed tools exist globally (`csv_lookup`, `calculator`, `datetime_tool`, `weather_open_meteo`), and agents can execute only tools attached to their `AgentDefinition`.
   - `calculator` uses a safe Python `ast` expression evaluator (never `eval()`/`exec()`, rejects imports, attribute access, division by zero, and excessive exponents).
   - `csv_lookup` validates column names against actual CSV headers and neutralizes leading spreadsheet formula characters (`=`, `+`, `-`, `@`).
   - Zero arbitrary Python execution, zero shell execution, and zero model-directed unrestricted URL fetching.
4. **Secret Protection**:
   - Output redaction scrubs API keys (`sk-*`) and GitHub tokens (`ghp_*`, `gho_*`) before returning answers or writing logs.
   - `.env` is excluded via `.gitignore`; no server-side credentials are exposed via API responses.
5. **Static & Automated Security Verification**:
   - `bandit -r backend -x backend/tests -ll`: **0 Medium, 0 High findings** across 6,294 LOC.
   - `backend/tests/test_security.py`: Verifies path traversal, fake PDFs, oversized files, poisoned documents, unsafe calculator inputs, CSV formula neutralization, tool allowlists, and secret redaction.

## Explicit Limitations (Non-Enterprise Demo Scope)
- Single-tenant architecture with no user authentication, RBAC, SSO, or tenant isolation.
- Free-tier cloud deployments use ephemeral local filesystems; uploaded files do not survive container restarts.
- No hardware-level sandbox isolation around local Ollama processes.
