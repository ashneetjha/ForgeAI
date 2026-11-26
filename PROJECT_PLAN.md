# ForgeAI — Project Implementation Plan

## Objective
Build **ForgeAI**, an autonomous multi-agent GenAI engineering factory that takes a natural-language brief and a heterogeneous knowledge base (PDF, TXT, MD, CSV) in English and/or Hindi, inspects groundability, designs and optimizes a standalone runnable agent through a 10-agent pipeline, evaluates it with bias-resistant hybrid judging, and delivers verifiable quality/security reports.

## Scope & Requirements Matrix
- **Mandatory (M1–M9)**: Intake interviewer, groundability guard, agent generator, >=20-case auto-generated evaluation suite, bias-resistant hybrid judge, critic–optimizer loop (<=3 iterations), honest quality reporting, runnable generic runtime (CLI + Web), and two distinct end-to-end demonstrations (HR Policy Assistant + Ship-Spare Procurement Assistant).
- **Optional Stretch Goals (S1–S5)**:
  - **S1**: Prompt Tournament (2–3 candidate prompts scored on calibration/held-out split).
  - **S2**: Budget Enforcement (LLM calls, token estimates, latency, iteration cap <=3, early stopping).
  - **S3**: Human Approval Checkpoint (inspect/edit requirements, preserve original vs. approved diff, autonomous bypass mode).
  - **S4**: Factory vs. Human Baseline Comparison on the HR Policy scenario using identical docs, tests, retrieval, and rubric.
  - **S5**: Document Regression Mode (content-hash change detection, selective re-index, regression suite replay, non-destructive history).
- **Multilingual (EN + HI)**: Full i18next frontend (Inter + Noto Sans Devanagari), English/Hindi/code-mixed agent generation, multilingual citations preserving original source references, and >=5 Hindi/code-mixed evaluation cases per 20-case run.
- **Zero-Cost Policy**: Local Ollama inference (`qwen3:8b`, `nomic-embed-text`), optional verified free-tier OpenAI-compatible remote providers, deterministic `mock` provider explicitly labelled for automated testing, and committed demonstration artifacts viewable with zero API keys.

## Execution Phases
1. **Inspection & Planning**: Repo init, `PROJECT_PLAN.md`, `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/REQUIREMENTS_TRACEABILITY.md`.
2. **Core Backend**: Schemas, security validators, ingestion (PDF/TXT/MD/CSV), hybrid RAG (BM25 + TF-IDF/embeddings + RRF + rerank), 4 safe allowlisted tools (CSV lookup, AST calculator, timezone date/time, Open-Meteo weather), provider abstraction (Ollama, OpenAI-compatible, deterministic mock), and 10 specialized agents with committed prompt templates.
3. **Evaluation, Optimization & Stretch Goals**: Auto dataset generator (>=20 cases, EN/HI/code-mixed), hybrid deterministic+LLM bias-protected judge, critic failure classifier, allowlisted patch optimizer (<=3 iterations), prompt tournament, budget controller, human checkpoint workflow, HR manual baseline, document regression engine, SSE streaming orchestration state machine, and FastAPI REST + SSE endpoints.
4. **Frontend Dashboard**: React 19 + TypeScript + Vite + Tailwind CSS + Recharts + Lucide + i18next (EN/HI) + Light/Dark design tokens + all 15 required screens backed by real backend state and committed artifacts.
5. **End-to-End Demonstrations**: Generate authentic synthetic datasets (HR Policy PDFs + Ship-Spare Procurement CSV & PDFs), execute both complete factory runs, run HR baseline comparison and document regression test, and commit all artifacts.
6. **Verification & QA**: Pytest unit/integration/agent/security/multilingual suite, Ruff, Bandit, Vitest + React Testing Library, TypeScript build, Playwright responsive/E2E verification, GitHub Actions CI.
7. **Publication & Free Deployment**: Clean multi-commit push to `https://github.com/ashneetjha/ForgeAI`, Render Blueprint (`render.yaml`) free-tier deployment, live health/CORS/UI/demo verification, and `COMPLETION_REPORT.md`.
