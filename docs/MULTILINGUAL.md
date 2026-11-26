# ForgeAI — English + Hindi (हिन्दी) Multilingual Architecture

## 1. Frontend Internationalization (`frontend/src/i18n/index.ts`)
- Built with `i18next` and `react-i18next` with complete `en` and `hi` translation catalogs covering all 15 routes, navigation, forms, empty states, badges, reports, and settings.
- Persistent language toggle in the header and Settings page syncs `document.documentElement.lang` (`en` / `hi`) and `localStorage`.
- Typography pairs **Inter** for English, **Noto Sans Devanagari** (with `line-height: 1.68` in `html[lang="hi"]`) for Hindi Devanagari readability, and **JetBrains Mono** for code, JSON, and traces.

## 2. AI Multilingual Runtime & Cross-Lingual RAG
- **Language Detection (`backend/ingestion/processor.py`)**: Classifies Unicode Devanagari (`\u0900-\u097F`), Latin, and Romanized Hindi (Hinglish) markers into `en`, `hi`, or `code_mixed`.
- **Cross-Lingual Retrieval (`backend/retrieval/hybrid_rag.py`)**: Combines Devanagari-aware tokenization, character n-gram TF-IDF cosine similarity (`char_wb` 3–5), BM25Okapi, and a bilingual Hindi↔English lexical expansion bridge fused with Reciprocal Rank Fusion (RRF).
- **Verbatim Citation Integrity**: When an English policy PDF supports a Hindi answer, the runtime preserves the original `[Source: filename, p.X]` citation verbatim and marks `translated_note` to distinguish translated explanation from original English evidence.
- **Dedicated Hindi Prompts**: Stored in [`prompts/architect/system_hi.txt`](../prompts/architect/system_hi.txt) and persisted on every generated `AgentDefinition.system_prompt_hi`.

## 3. Multilingual Evaluation Results (Verified on Ollama `qwen3:8b`)
- **Demo 1 (HR Policy Assistant)**: 6/20 Hindi & code-mixed cases → `EN=0.98`, `HI=0.98`, `Code-Mixed=0.96`.
- **Demo 2 (Ship-Spare Procurement)**: 6/20 Hindi & code-mixed cases → `EN=0.97`, `HI=0.99`, `Code-Mixed=0.90`.

## 4. Honest Multilingual Limitations
- Open-weight local models vary in Devanagari nuance; `qwen3:8b` exhibits strong bilingual fluency, whereas deterministic mock mode uses Hindi framing around verbatim extracted English source sentences.
- Technical maritime part codes (`SP-1001`, `IMO MEPC.107(49)`) intentionally remain in Latin script inside Hindi responses for operational safety.
