# ForgeAI — System Architecture

## 1. Architectural Overview
ForgeAI is a single-developer-maintainable, production-minded monorepo separating the **Autonomous Factory Engine** (FastAPI + Python 3.11+) from the **Bilingual Operations Studio** (React + TypeScript + Vite) while keeping the **Generated Agent Runtime** completely decoupled so exported agents execute independently via CLI or API.

```mermaid
flowchart LR
    UI["React + TS Bilingual Dashboard (EN/HI)"] <-->|REST + SSE| API["FastAPI Gateway"]
    API --> ORCH["Stateful Orchestration Engine"]
    ORCH --> A["A: Intake"]
    A --> B["B: Doc Intel"]
    B --> C["C: Groundability"]
    C --> HC{"S3: Human Checkpoint"}
    HC --> D["D: Architect"]
    D --> PT["S1: Prompt Tournament"]
    PT --> E["E: Eval Designer"]
    E --> F["F: Runtime Agent"]
    F --> G["G: Hybrid Judge"]
    G --> H["H: Critic"]
    H --> I["I: Optimizer (<=3 iters)"]
    I -->|Re-evaluate| F
    G --> J["J: Quality & Security Auditor"]
    J --> RPT["Final Report + Artifacts"]

    subgraph Core Services
      RAG["Hybrid RAG (BM25 + TF-IDF/Embeddings + RRF)"]
      TOOLS["Allowlisted Tools (CSV, AST Calc, DateTime, Weather)"]
      PROV["Provider Layer (Ollama / Free OpenAI-Compat / Mock)"]
      BUDGET["S2: Budget Controller"]
      REG["S5: Regression Engine"]
      BASE["S4: Human Baseline Harness"]
    end

    F --- RAG
    F --- TOOLS
    ORCH --- PROV
    ORCH --- BUDGET
```

## 2. Backend Layers (`backend/`)
- `schemas/`: Strict Pydantic v2 contracts for every agent I/O, run state, SSE event, evaluation case, scorecard, tournament, budget, baseline, and regression report.
- `ingestion/`: Secure file validator (extension, MIME, size cap, path traversal guard), extractors for PDF (PyMuPDF), TXT, MD, CSV, SHA-256 content fingerprinting, language detection (Devanagari/Latin/code-mixed heuristics), and overlapping page-preserving chunker.
- `retrieval/`: Hybrid retriever combining BM25Okapi-style lexical scoring + cosine TF-IDF (or optional Ollama/SentenceTransformer embeddings) fused via Reciprocal Rank Fusion (RRF), plus lightweight lexical/semantic reranking and full per-chunk provenance.
- `tools/`: Four strictly allowlisted, schema-validated tools:
  1. `csv_lookup`: Column-validated safe filtering/aggregation over registered CSV files.
  2. `calculator`: Python `ast`-based safe arithmetic parser (zero `eval()`/`exec()`).
  3. `datetime_tool`: Timezone-aware current date/time via `zoneinfo`.
  4. `weather_open_meteo`: Opt-in Open-Meteo API client (only attached when explicitly required by the brief).
- `providers/`: Unified `LLMProvider` abstraction supporting:
  - `OllamaProvider` (primary local zero-cost inference with live `/api/tags` discovery)
  - `OpenAICompatibleProvider` (optional free-tier remote endpoint with explicit opt-in)
  - `DeterministicMockProvider` (reproducible testing/fallback, strictly tagged `execution_mode="deterministic_mock"`).
- `agents/`: Agents A–J with prompt loading from `prompts/`.
- `evaluation/`, `optimization/`, `tournament/`, `baseline/`, `regression/`, `budgets/`, `security/`, `reporting/`: Dedicated domain modules keeping orchestration clean and unit-testable.
- `orchestration/`: Async stateful pipeline engine with SQLite + JSON artifact persistence and live Server-Sent Events (SSE) stream.

## 3. Frontend Architecture (`frontend/`)
- React + TypeScript + Vite + Tailwind CSS v4 (semantic CSS custom properties for Light `#F7F8FC` and Dark `#0B1020` palettes).
- `i18next` + `react-i18next` with full `en` and `hi` translation namespaces, persistent switcher, and Inter + Noto Sans Devanagari + JetBrains Mono font stack.
- 15 application routes backed by TanStack Query and live SSE subscriptions, plus seamless offline viewing of committed demonstration runs when no live LLM provider is connected on free-tier hosting.

## 4. Deployment Topology (Free Tier)
- `render.yaml` deploys:
  - **Backend**: Render Free Web Service running Uvicorn/FastAPI with committed `artifacts/` and `demo_data/` bundled in the repository.
  - **Frontend**: Render Free Static Site built from `frontend/dist` pointing to the backend URL via `VITE_API_BASE_URL`, with SPA rewrites and CORS configured.
- Cold-start awareness and ephemeral-storage notices are surfaced cleanly in the UI.
