# ForgeAI — The Autonomous Multi-Agent Factory

**ForgeAI** is an autonomous, zero-cost, bilingual (**English + हिन्दी**) multi-agent GenAI engineering platform that constructs, grounds, evaluates, optimizes, audits, and executes standalone RAG & tool-augmented AI agents from a natural-language brief and a heterogeneous document corpus (`PDF`, `TXT`, `MD`, `CSV`).

> Built for the **Ocean AI — Junior GenAI Engineer Campus Recruitment Assessment**, implementing **all 9 mandatory requirements (M1–M9)** and **all 5 optional stretch goals (S1–S5)** with **zero paid API dependencies**.

## Submission Links (Demo Video, Live App & Repository)
- **Recorded Project Demo Video (Google Drive)**: https://drive.google.com/file/d/1enfZYbFSEJlv-Fv2hdtZK9Hwy5skxSN0/view?usp=sharing
- **Live Hosted Application (Render Free Static Site)**: https://forgeai-frontend-p9k6.onrender.com
- **Live Backend API & Swagger Docs (Render Free Web Service)**: https://forgeai-backend-vvh0.onrender.com/docs
- **Live Health Check**: https://forgeai-backend-vvh0.onrender.com/api/health
- **GitHub Repository**: https://github.com/ashneetjha/ForgeAI

> Note: Free-tier backend services spin down after 15 minutes of inactivity (~25–35s cold start). Both committed real-Ollama (`qwen3:8b`) demonstration runs load immediately with zero API keys.

---

## Key Highlights

- **10 Specialized Agents (A–J)** with bounded responsibilities, dedicated prompt templates in [`prompts/`](prompts/), Pydantic v2 schemas, execution traces, and versioned JSON artifacts.
- **Full Bilingual Platform (English + हिन्दी)**: Complete `i18next` UI (`Inter` + `Noto Sans Devanagari` + `JetBrains Mono`), English/Hindi/Hinglish query detection, cross-lingual hybrid retrieval, and verbatim original-source citation preservation.
- **Bias-Protected Hybrid Evaluation (M4–M5)**: Auto-generates **≥20 document-grounded multilingual test cases** (10 answerable, 5 out-of-scope, 5 edge cases including ≥5 Hindi/code-mixed) and evaluates with deterministic citation authority (LLM judges can never override failed citation provenance checks).
- **Critic–Optimizer Loop (M6)**: Root-cause failure classification (`retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal`) driving allowlisted configuration patches capped strictly at **≤3 iterations**.
- **All 5 Optional Stretch Goals (S1–S5)**:
  - **S1 — Prompt Tournament**: Competes 3 distinct prompt strategies across calibration and held-out validation splits.
  - **S2 — Budget Enforcement**: Tracks LLM calls, estimated/reported tokens, latency, iterations, and early-stopping decisions (`$0.00` zero-cost policy).
  - **S3 — Human Approval Checkpoint**: Dedicated UI + API to inspect, revise, diff, and approve requirements while preserving the original Agent A output.
  - **S4 — Factory vs. Human Baseline**: Honest, unmanipulated head-to-head benchmark on the HR Policy scenario using identical docs, tests, provider, and rubric.
  - **S5 — Document Regression Mode**: SHA-256 content-hash change detection, selective re-indexing, and non-destructive regression suite replay.
- **Decoupled Standalone Runtime (M8)**: Every generated `agent_definition.json` runs independently of the factory via CLI (`scripts/run_agent_cli.py`) or Web Playground.
- **Two Real End-to-End Ollama (`qwen3:8b`) Demonstrations (M9)** committed under [`artifacts/demo_runs/`](artifacts/demo_runs/).

---

## System Architecture

```mermaid
flowchart LR
    UI["React + TS Bilingual Dashboard (EN/HI, Light/Dark)"] <-->|REST + SSE| API["FastAPI Gateway"]
    API --> ORCH["Stateful Orchestration Engine"]
    ORCH --> A["Agent A: Intake"]
    ORCH --> B["Agent B: Doc Intelligence"]
    ORCH --> C["Agent C: Groundability & Safety"]
    C --> HC{"S3: Human Checkpoint"}
    HC --> D["Agent D: Agent Architect"]
    D --> E["Agent E: Eval Designer (>=20)"]
    E --> PT["S1: Prompt Tournament"]
    PT --> FG["Agents F+G: Runtime & Hybrid Judge"]
    FG --> HI["Agents H+I: Critic & Optimizer (<=3)"]
    HI -->|Re-evaluate| FG
    FG --> J["Agent J: Quality & Security Auditor"]
    J --> RPT["Honest Final Report & Artifacts"]
```

---

## Verified Real-Model Demonstration Results (Ollama `qwen3:8b`)

Both required scenarios were executed end-to-end against local **Ollama `qwen3:8b`** (`execution_mode: real_local_ollama`) with zero paid APIs:

| Metric | Demo 1: HR Policy Assistant (`hr_policy_demo`) | Demo 2: Ship-Spare Procurement (`ship_procurement_demo`) |
|---|---|---|
| **Execution Mode & Model** | `real_local_ollama` (`qwen3:8b`) | `real_local_ollama` (`qwen3:8b`) |
| **Documents / Chunks** | 3 multi-page PDFs (10 chunks) | 1 CSV + 2 multi-page PDFs (20 chunks) |
| **Eval Cases Generated** | 20 (10 ans, 5 OOS, 5 edge; 6 HI/code-mixed) | 20 (10 ans, 5 OOS, 5 edge; 6 HI/code-mixed) |
| **Initial → Final Score** | **97.5% → 97.5%** (`20/20` passed) | **96.5% → 96.5%** (`20/20` passed) |
| **Language Scores (EN / HI / Mix)** | `0.98` / `0.98` / `0.96` | `0.97` / `0.99` / `0.90` |
| **Attached Tools (Allowlisted)** | `datetime_tool` | `calculator`, `csv_lookup`, `datetime_tool` (`weather_open_meteo` excluded) |
| **Human Checkpoint (S3)** | Interactive — human revised tone & added unsupported check | Autonomous bypass with conservative assumptions |
| **Security Audit (Agent J)** | **PASSED** (`1.00`, 7 checks, 0 findings) | **PASSED** (`1.00`, 7 checks, 0 findings) |
| **Budget Usage (S2)** | 41/85 calls, ~31,058 est. tokens (`$0.00`) | 40/85 calls, ~42,368 est. tokens (`$0.00`) |
| **HR Human Baseline (S4)** | Factory `0.975` vs. Hand-Authored `0.994` (`-0.019`, honest) | N/A (HR scenario benchmark) |
| **Document Regression (S5)** | `v1 → v2` detected 1 modified + 1 added (`-0.002`, 0 broken) | Supported via `/api/runs/{run_id}/regression` |

All artifacts are committed in [`artifacts/demo_runs/`](artifacts/demo_runs/), [`artifacts/baseline/`](artifacts/baseline/), and [`artifacts/regression/`](artifacts/regression/).

---

## Quick Start (Local Development)

### 1. Prerequisites
- Python 3.11+
- Node.js 20+
- Optional (for local zero-cost LLM inference): [Ollama](https://ollama.com/) with an open-weight multilingual model:
  ```bash
  ollama pull qwen3:8b
  ```

### 2. Backend Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm ci
npm run dev
```
Open `http://localhost:5173`. All committed demo runs are immediately viewable even without Ollama running.

### 4. Standalone Generated Agent CLI (M8)
Run any exported `agent_definition.json` independently of the factory:
```bash
python scripts/run_agent_cli.py \
  --agent artifacts/demo_runs/ship_procurement_demo/agent_definition.json \
  --docs demo_data/ship_procurement \
  --query "What is the unit price and total cost for 5 units of SP-1001?"
```

### 5. Re-Running End-to-End Demonstrations
```bash
python scripts/generate_demo_data.py
python scripts/run_demos.py --provider ollama   # or --provider mock for instant offline verification
```

---

## Provider & Zero-Cost Policy

| Provider ID | Mode Label | Cost | Behavior |
|---|---|---|---|
| `ollama` | `real_local_ollama` | `$0.00` | Discovers installed local models dynamically via `/api/tags`. |
| `openai_compatible` | `real_remote_free` | `$0.00` | Disabled by default; explicit opt-in via `OPENAI_COMPAT_*` env vars for verified free-tier endpoints. |
| `mock` | `deterministic_mock` | `$0.00` | Explicitly labelled deterministic test/extractive fallback engine. Never labelled as real LLM output. |

---

## Automated Testing & Quality Gates

```bash
# Backend unit, agent, evaluation, stretch-goal, multilingual, security & API tests
pytest -v backend/tests

# Static linting & security scanning
ruff check backend scripts
bandit -r backend -x backend/tests -ll

# Frontend typecheck, production build & Vitest + React Testing Library
cd frontend && npm run build && npm run test
```

Latest verified results:
- **Pytest**: `17 passed` (0 failed, 0 skipped)
- **Ruff**: `All checks passed`
- **Bandit (`-ll`)**: `0 Medium, 0 High` across 6,294 LOC
- **Vitest + RTL**: `1 passed` (EN↔HI switching, Light↔Dark switching, dashboard metrics, wizard navigation)
- **Vite Production Build**: `✓ built cleanly`

---

## Documentation Index
- [Architecture (`docs/ARCHITECTURE.md`)](docs/ARCHITECTURE.md)
- [10-Agent Specification (`AGENTS.md`)](AGENTS.md)
- [Requirements Traceability (`docs/REQUIREMENTS_TRACEABILITY.md`)](docs/REQUIREMENTS_TRACEABILITY.md)
- [Evaluation & Anti-Bias Methodology (`docs/EVALUATION.md`)](docs/EVALUATION.md)
- [Multilingual EN/HI Design (`docs/MULTILINGUAL.md`)](docs/MULTILINGUAL.md)
- [Security Architecture & Limitations (`docs/SECURITY.md`)](docs/SECURITY.md)
- [Free-Tier Deployment Guide (`docs/DEPLOYMENT.md`)](docs/DEPLOYMENT.md)
- [Demonstrations & 5–7 Min Presentation Script (`docs/DEMONSTRATIONS.md`)](docs/DEMONSTRATIONS.md)
- [Final Engineering Completion Report (`COMPLETION_REPORT.md`)](COMPLETION_REPORT.md)

## Known Limitations
- Designed as a single-tenant engineering demonstration platform; does not include multi-tenant RBAC, SSO, or encrypted external object storage.
- Hosted free-tier instances experience cold starts (~25–30s) and ephemeral filesystems; committed demo artifacts persist in git, while newly uploaded files exist for the lifetime of the container instance.
- Local Ollama inference is not installed on free-tier cloud containers; hosted deployments transparently display committed real-Ollama demo artifacts and require an opt-in free-tier remote endpoint (or explicit deterministic mock mode) for live runs.
