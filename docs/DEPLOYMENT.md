# ForgeAI — Free-Tier Deployment Guide (Render)

ForgeAI is configured for **100% free-tier deployment** via [`render.yaml`](../render.yaml) (Render Blueprint) and [`Dockerfile`](../Dockerfile).

## Topology
1. **`forgeai-backend`** (Render Free Web Service, Python 3.11):
   - Build: `pip install --upgrade pip && pip install -r requirements.txt`
   - Start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
   - Health check: `GET /api/health`
   - Bundles committed `artifacts/` and `demo_data/` so both real Ollama demonstrations (`hr_policy_demo`, `ship_procurement_demo`), the S4 HR baseline, and the S5 regression report are immediately available with zero API keys.
2. **`forgeai-frontend`** (Render Free Static Site):
   - Build: `cd frontend && npm ci && npm run build`
   - Publish path: `frontend/dist`
   - SPA fallback rewrite (`/* -> /index.html`)
   - Auto-wires `VITE_API_BASE_URL` to `forgeai-backend` host via Render Blueprint `fromService`.

## Important Free-Tier Constraints
- **Cold Starts**: Free Render Web Services spin down after 15 minutes of inactivity; the first request after idle takes ~20–35 seconds. This notice is surfaced transparently in the dashboard UI.
- **Ephemeral Filesystem**: Newly uploaded files live only in the container's temporary filesystem; committed demo artifacts remain durable in Git.
- **Inference on Hosted Free Tier**: Local Ollama is not installed on Render free containers. The hosted app transparently displays committed real-Ollama demonstration runs, allows live interactive playground/mock-mode runs (explicitly badged `Deterministic Mock`), and supports optional opt-in free-tier OpenAI-compatible endpoints via `OPENAI_COMPAT_*` environment variables.

## Deployment via Render Blueprint
1. Push repository to `https://github.com/ashneetjha/ForgeAI`.
2. In Render Dashboard → **New + → Blueprint**, connect `ashneetjha/ForgeAI` and select `render.yaml` (free tier only — no paid upgrades).
3. Verify `GET https://<backend>/api/health`, `GET https://<backend>/api/runs`, and open `https://<frontend>/`.
