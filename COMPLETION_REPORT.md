# ForgeAI — Final Engineering Completion Report

**Project**: ForgeAI — The Autonomous Multi-Agent Factory  
**Repository**: https://github.com/ashneetjha/ForgeAI (`main`)  
**Recorded Demo Video (Google Drive)**: https://drive.google.com/file/d/1enfZYbFSEJlv-Fv2hdtZK9Hwy5skxSN0/view?usp=sharing  
**Live Frontend (Render Free Static Site)**: https://forgeai-frontend-p9k6.onrender.com  
**Live Backend API (Render Free Web Service)**: https://forgeai-backend-vvh0.onrender.com  
**Date**: 2026-11-30  

---

## 1. Executive Summary

ForgeAI has been designed, implemented, tested, verified end-to-end with **real local Ollama (`qwen3:8b`) inference**, published to `https://github.com/ashneetjha/ForgeAI`, verified in GitHub Actions CI, and deployed live on **Render Free Tier** with **zero paid API dependencies**.

All **9 mandatory requirements (M1–M9)** and all **5 optional stretch goals (S1–S5)** are implemented, automated-tested, and independently verified with committed artifacts.

---

## 2. Requirements & Definition-of-Done Verification

| Category | Status | Verified Evidence |
|---|---|---|
| **M1 — Intake Interviewer** | Verified | `backend/agents/intake.py`, <=5 clarifying Qs, EN/HI brief parsing, interactive & autonomous modes |
| **M2 — Groundability Guard** | Verified | `backend/agents/groundability.py`, supported/partial/unsupported/contradictory classification + prompt-injection scanner |
| **M3 — Agent Generator** | Verified | `backend/agents/architect.py`, Pydantic v2 `AgentDefinition` with EN/HI prompts, hybrid RAG config, allowlisted tools |
| **M4 — Auto Eval Dataset (>=20)** | Verified | `backend/agents/eval_designer.py`: 20 cases per demo (10 answerable, 5 OOS, 5 edge; 6 HI/code-mixed each) |
| **M5 — Anti-Bias Hybrid Judge** | Verified | `backend/agents/judge.py`: deterministic citation authority (cannot be overridden by LLM), blind rubric, verbosity penalty |
| **M6 — Critic–Optimizer (<=3 iters)** | Verified | `backend/agents/critic.py`, `backend/agents/optimizer.py`: 4 failure classes + secondary tags, allowlisted patcher, hard <=3 cap |
| **M7 — Honest Quality Reporting** | Verified | `backend/agents/auditor.py`: independent Agent J audit never alters scores; explicit limitations & provider badges |
| **M8 — Runnable Generic Runtime** | Verified | `backend/agents/runtime.py`, `scripts/run_agent_cli.py`, `/api/runs/{id}/chat` decoupled from factory |
| **M9 — Two Complete Demos** | Verified | `artifacts/demo_runs/hr_policy_demo/` + `artifacts/demo_runs/ship_procurement_demo/` (both real Ollama `qwen3:8b`) |
| **S1 — Prompt Tournament** | Verified | `backend/tournament/engine.py`: 3 competing strategies scored across calibration + held-out validation splits |
| **S2 — Budget Enforcement** | Verified | `backend/budgets/tracker.py`: LLM calls, estimated/reported tokens, latency, <=3 iter cap, early stopping, `$0.00` label |
| **S3 — Human Approval Checkpoint** | Verified | `/approve`, `/revise`, `CheckpointPage.tsx`, preserves original vs. approved diff (`hr_policy_demo/human_checkpoint.json`) |
| **S4 — Factory vs. Human Baseline** | Verified | `backend/baseline/hr_manual_baseline.py` + `comparator.py`: honest benchmark (`Factory 0.975` vs. `Human 0.994`, delta `-0.019`) |
| **S5 — Document Regression Mode** | Verified | `backend/regression/engine.py`: SHA-256 diff (`Leave_Policy_2026.pdf` modified, `Remote_Work_Addendum_2026.md` added), history preserved |
| **EN + हिन्दी Multilingual** | Verified | Full `i18next` EN/HI UI (Inter + Noto Sans Devanagari), EN/HI/Hinglish RAG & runtime, Hindi refusals, verbatim citations |
| **15-Screen Light/Dark Responsive UI** | Verified | All 15 screens backed by live API/SSE state; system/light/dark theme tokens + FOUC guard; keyboard-scrollable responsive tables |

---

## 3. Real-Model Demonstration Metrics (Ollama `qwen3:8b`)

| Demo Run | Execution Mode | Eval Score (Init → Final) | Cases Passed | Language Scores (EN / HI / Mix) | Security Audit | Budget Used |
|---|---|---|---|---|---|---|
| `hr_policy_demo` | `real_local_ollama` (`qwen3:8b`) | `97.5% → 97.5%` | `20/20` | `0.98` / `0.98` / `0.96` | PASSED (`1.00`, 0 findings) | 41/85 calls, ~31,058 est. tok (`$0.00`) |
| `ship_procurement_demo` | `real_local_ollama` (`qwen3:8b`) | `96.5% → 96.5%` | `20/20` | `0.97` / `0.99` / `0.90` | PASSED (`1.00`, 0 findings) | 40/85 calls, ~42,368 est. tok (`$0.00`) |

- **S4 HR Human Baseline (`artifacts/baseline/hr_baseline_comparison.json`)**: Hand-authored manual HR agent achieved `0.994` vs. ForgeAI `0.975` (`-0.019`), reported transparently without manipulation, detailing where each system excels.
- **S5 HR Document Regression (`artifacts/regression/hr_policy_regression.json`)**: Comparing `hr_policy` → `hr_policy_v2` detected 1 modified PDF + 1 added Markdown file via SHA-256 and replayed all 20 cases (`0.975 → 0.973`, `0` newly broken) while keeping historical artifacts immutable.
- **M8 Standalone CLI Verification**: Verified `scripts/run_agent_cli.py` against `ship_procurement_demo/agent_definition.json` executing `csv_lookup` + safe AST `calculator` (`5 * 1450.0 = 7250.0`) with verified citations.

---

## 4. Automated Test, Lint & Security Results

| Check | Command | Result |
|---|---|---|
| **Backend Unit, Agent, Eval, Stretch, Security & API Tests** | `.venv/bin/pytest -v backend/tests` | **17 passed, 0 failed, 0 skipped** (`1.32s`) |
| **Backend Linter** | `.venv/bin/ruff check backend scripts` | **All checks passed (0 errors)** |
| **Backend Security Scanner** | `.venv/bin/bandit -r backend -x backend/tests -ll` | **0 Medium, 0 High findings** (6,294 LOC) |
| **Frontend Typecheck & Production Build** | `npm --prefix frontend run build` | **0 TypeScript errors; Vite bundle built in `1.36s`** |
| **Frontend UI Tests (Vitest + RTL)** | `npm --prefix frontend run test` | **1 passed** (EN↔HI switch, Light↔Dark switch, metrics, wizard nav) |
| **GitHub Actions CI (`ForgeAI CI`)** | Push to `ashneetjha/ForgeAI` (`main`) | **Green (`✓`, 40s–41s)** |
| **Render Blueprint Validation** | `render blueprints validate render.yaml` | **`valid: true` (2 services)** |

---

## 5. Live Post-Deployment Verification (Render Free Tier)

Verified directly against the live hosted URLs:
- `GET https://forgeai-backend-vvh0.onrender.com/api/health` → `HTTP 200`, `{"status":"ok","environment":"production","runs_loaded":2}`
- `GET /api/system/status`, `/api/providers`, `/api/tools`, `/api/runs`, `/api/runs/hr_policy_demo/evaluations`, `/tournament`, `/baseline`, `/report`, `/api/runs/ship_procurement_demo/agent` → all `HTTP 200` with `access-control-allow-origin: *`
- `POST https://forgeai-backend-vvh0.onrender.com/api/runs/ship_procurement_demo/chat` → `HTTP 200` grounded answer with verified citations and `csv_lookup` + `calculator` tool execution
- `POST https://forgeai-backend-vvh0.onrender.com/api/runs/hr_policy_demo/chat` (Hindi answerable + Hindi out-of-scope refusal) → `HTTP 200` Devanagari answer & Devanagari refusal verified
- `GET https://forgeai-frontend-p9k6.onrender.com/` → `HTTP 200`, verified compiled JS bundle references `forgeai-backend-vvh0.onrender.com` and includes full Hindi `i18next` translations

### Honest Note on Visual Browser Capture
Local Google Chrome remote debugging (`DevToolsActivePort`) was not enabled in this environment, so automated live-browser screenshots via Chrome DevTools could not be captured. Interactive DOM/state behavior (EN↔HI switching, Light↔Dark theme toggling, routing, and API data rendering) was verified via Vitest + React Testing Library, and live hosted bundle/API/CORS integrity was verified via automated HTTP smoke tests. Manual 5–7 minute video recording steps are documented in [`docs/DEMONSTRATIONS.md`](docs/DEMONSTRATIONS.md).
