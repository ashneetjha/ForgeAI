# ForgeAI — Demonstrations & Recorded Presentation

- **Recorded Project Demo Video (Google Drive)**: https://drive.google.com/file/d/1enfZYbFSEJlv-Fv2hdtZK9Hwy5skxSN0/view?usp=sharing
- **Live Hosted Dashboard**: https://forgeai-frontend-p9k6.onrender.com
- **Live Backend API**: https://forgeai-backend-vvh0.onrender.com/docs

## Committed End-to-End Demonstrations

### Demo 1 — OceanTech HR Policy Assistant (`hr_policy_demo`)
- **Knowledge Base**: `demo_data/hr_policy/` (`Leave_Policy_2026.pdf`, `Attendance_Policy_2026.pdf`, `Employee_Benefits_2026.pdf`)
- **Provider**: Real local Ollama (`qwen3:8b`, `real_local_ollama`)
- **Highlights**:
  - S3 Interactive Human Checkpoint paused after Agent C, recorded human edits (added unsupported topic check + bilingual tone), and preserved original vs. approved requirements.
  - S1 Prompt Tournament compared 3 candidate prompts across calibration & held-out validation splits.
  - Achieved **97.5% (`20/20` passed)** across EN (`0.98`), HI (`0.98`), and Code-Mixed (`0.96`).
  - S4 Head-to-Head Human Baseline evaluated honestly (`Factory 0.975` vs. `Human 0.994`, delta `-0.019`).
  - S5 Document Regression (`hr_policy_v2`: modified `Leave_Policy_2026.pdf`, added `Remote_Work_Addendum_2026.md`) detected exact SHA-256 diffs and replayed all 20 cases (`0.975 → 0.973`, `0` newly broken).

### Demo 2 — Marine Fleet Ship-Spare Procurement Assistant (`ship_procurement_demo`)
- **Knowledge Base**: `demo_data/ship_procurement/` (`spare_parts_catalogue.csv`, `Approved_Suppliers_Directory.pdf`, `Technical_Specifications_Manual.pdf`)
- **Provider**: Real local Ollama (`qwen3:8b`, `real_local_ollama`)
- **Highlights**:
  - Autonomous mode attached `csv_lookup`, `calculator`, and `datetime_tool` while excluding irrelevant `weather_open_meteo`.
  - Groundability Guard flagged 1 unsupported capability and 1 cross-document numeric discrepancy.
  - Achieved **96.5% (`20/20` passed)** across EN (`0.97`), HI (`0.99`), and Code-Mixed (`0.90`).
  - Verified independently via CLI (`scripts/run_agent_cli.py`) executing `csv_lookup` + AST `calculator` (`5 * 1450.0 = 7250.0`).

---

## 5–7 Minute Presentation Recording Script & Checklist

| Time | Screen / Action | Talking Points |
|---|---|---|
| **0:00–0:45** | **Overview Dashboard (`/`)** | Introduce ForgeAI as a 10-agent autonomous factory (not a chatbot). Show real KPIs from committed Ollama runs, toggle **Light ↔ Dark** mode, and switch UI to **हिन्दी** and back to **English**. |
| **0:45–1:30** | **New Agent Wizard (`/wizard`)** | Show natural-language brief entry, PDF/CSV upload, Interactive vs. Autonomous mode, S2 budget controls, hybrid RAG settings, and zero-cost provider discovery. |
| **1:30–2:15** | **Documents (`/documents`) & Human Approval (`/checkpoint`)** | Walk through SHA-256 inventory, Agent C Groundability Matrix, prompt-injection scan, and S3 Original-vs-Approved diff audit trail on `hr_policy_demo`. |
| **2:15–3:00** | **Generated Agent (`/agent`) & Prompt Tournament (`/tournament`)** | Inspect Pydantic-validated `AgentDefinition` (EN + HI prompts, allowlisted tools, standalone CLI snippet) and S1 3-candidate tournament chart. |
| **3:00–3:50** | **Evaluation Studio (`/evaluation`) & Optimization (`/optimization`)** | Filter 20+ EN/HI/Code-Mixed cases, inspect deterministic citation authority safeguards, and explain Critic–Optimizer allowlisted patching (<=3 iterations). |
| **3:50–4:35** | **Factory vs. Human (`/baseline`) & Regression (`/regression`)** | Highlight honest S4 comparison (`0.975` vs. `0.994` — no benchmark manipulation) and S5 SHA-256 v1→v2 regression report preserving historical artifacts. |
| **4:35–5:35** | **Agent Playground (`/playground`)** | Run live English, Hindi (Devanagari), Hinglish, and out-of-scope refusal queries; inspect verified citations and retrieved RAG chunks. |
| **5:35–6:20** | **Switch Active Run → Ship-Spare Procurement** | Demonstrate Demo 2 (`ship_procurement_demo`): query `5 units of SP-1001` showing `csv_lookup` + AST `calculator` (`7250.0`), cross-document specs, and Agent J's final quality & security report (`/reports`). |

### Pre-Recording Checklist
- [ ] Backend running (`uvicorn backend.main:app --port 8000`) with Ollama running locally (`ollama list` shows `qwen3:8b`).
- [ ] Frontend running (`npm --prefix frontend run dev`) at `1440×900` (plus quick DevTools mobile `390×844` check).
- [ ] Screen recorder set to 1080p @ 30fps with clear microphone audio.
