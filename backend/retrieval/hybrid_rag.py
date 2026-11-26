"""Hybrid BM25 + TF-IDF Semantic + Reciprocal Rank Fusion + Reranking with Hindi/English support."""

from __future__ import annotations

import re
from typing import Sequence

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.schemas.models import DocumentChunk, RetrievalConfig, RetrievedPassage

# Lightweight Hindi <-> English cross-lingual retrieval lexicon for domain-agnostic + HR/Procurement recall
BILINGUAL_BRIDGE: dict[str, list[str]] = {
    "छुट्टी": ["leave", "vacation", "pto", "annual", "sick", "casual"],
    "अवकाश": ["leave", "holiday", "annual", "casual", "maternity", "paternity"],
    "बीमारी": ["sick", "medical", "illness", "leave"],
    "मातृत्व": ["maternity", "parental", "leave"],
    "पितृत्व": ["paternity", "parental", "leave"],
    "उपस्थिति": ["attendance", "working", "hours", "shift", "biometric", "punctuality", "late"],
    "समय": ["hours", "timing", "shift", "schedule", "grace", "lead time"],
    "वेतन": ["salary", "payroll", "compensation", "allowance"],
    "लाभ": ["benefits", "insurance", "health", "wellness", "provident", "gratuity"],
    "बीमा": ["insurance", "health", "medical", "coverage", "dependents"],
    "स्वास्थ्य": ["health", "medical", "insurance", "wellness"],
    "घर से काम": ["remote", "work from home", "wfh", "hybrid"],
    "वर्क फ्रॉम होम": ["remote", "work from home", "wfh", "hybrid"],
    "बोनस": ["bonus", "incentive", "variable"],
    "नीती": ["policy", "rules", "guidelines"],
    "नीति": ["policy", "rules", "guidelines"],
    "आपूर्तिकर्ता": ["supplier", "vendor", "manufacturer", "approved"],
    "कीमत": ["price", "cost", "unit_price", "usd", "discount", "rate"],
    "दाम": ["price", "cost", "unit_price", "usd"],
    "पुर्जा": ["spare", "part", "component", "pump", "valve", "filter", "injector"],
    "पुर्जे": ["spare", "parts", "component"],
    "जहाज": ["ship", "vessel", "marine", "engine"],
    "स्टॉक": ["stock", "inventory", "availability", "in_stock", "quantity"],
    "उपलब्ध": ["available", "availability", "stock", "in_stock"],
    "डिलीवरी": ["delivery", "lead", "time", "days", "shipping", "dispatch"],
    "वारंटी": ["warranty", "guarantee", "certification", "iso"],
    "chutti": ["leave", "annual", "casual", "sick", "holiday"],
    "chuttiyan": ["leave", "annual", "casual", "sick", "holidays"],
    "bima": ["insurance", "health", "medical", "coverage"],
    "upasthiti": ["attendance", "hours", "timing", "late"],
    "kimat": ["price", "cost", "usd"],
    "daam": ["price", "cost", "usd"],
    "saman": ["spare", "parts", "catalogue", "stock"],
    "purza": ["spare", "part", "component"],
    "jahaj": ["ship", "vessel", "marine"],
    "vetan": ["salary", "payroll", "benefits"],
}

TOKEN_RE = re.compile(r"[A-Za-z0-9_\-]+|[\u0900-\u097F]+")


def tokenize_multilingual(text: str) -> list[str]:
    """Tokenize English, numbers/part-codes, and Devanagari words."""
    return [t.lower() for t in TOKEN_RE.findall(text) if len(t) > 1 or t.isdigit()]


def expand_bilingual_query(query: str) -> str:
    """Expand Hindi/Hinglish terms with English equivalents (and vice versa) to improve cross-lingual recall."""
    q_lower = query.lower()
    additions: list[str] = []
    for src, targets in BILINGUAL_BRIDGE.items():
        if src in q_lower:
            additions.extend(targets)
    if not additions:
        return query
    dedup = list(dict.fromkeys(additions))
    return f"{query} {' '.join(dedup)}"


class HybridRetriever:
    """In-memory hybrid BM25 + TF-IDF cosine retriever with RRF fusion and lightweight reranking."""

    def __init__(self, chunks: Sequence[DocumentChunk]):
        self.chunks: list[DocumentChunk] = list(chunks)
        self._tokenized_corpus: list[list[str]] = [
            tokenize_multilingual(f"{c.filename} {c.text}") for c in self.chunks
        ]
        self._bm25: BM25Okapi | None = (
            BM25Okapi(self._tokenized_corpus) if self._tokenized_corpus else None
        )
        self._vectorizer: TfidfVectorizer | None = None
        self._tfidf_matrix = None
        if self.chunks:
            # Character + word-friendly n-gram TF-IDF works across English, part codes, and Devanagari
            self._vectorizer = TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                lowercase=True,
                sublinear_tf=True,
                max_features=25000,
            )
            corpus_texts = [f"{c.filename}\n{c.text}" for c in self.chunks]
            self._tfidf_matrix = self._vectorizer.fit_transform(corpus_texts)

    def retrieve(
        self,
        query: str,
        config: RetrievalConfig | None = None,
    ) -> list[RetrievedPassage]:
        if not self.chunks or not query.strip():
            return []
        cfg = config or RetrievalConfig()
        effective_query = expand_bilingual_query(query) if cfg.enable_query_expansion else query
        query_tokens = tokenize_multilingual(effective_query)

        n = len(self.chunks)
        # 1. BM25 scores
        if self._bm25 is not None and query_tokens:
            raw_bm25 = np.asarray(self._bm25.get_scores(query_tokens), dtype=float)
            max_b = float(raw_bm25.max()) if raw_bm25.size else 0.0
            bm25_norm = raw_bm25 / max_b if max_b > 0 else np.zeros(n)
        else:
            bm25_norm = np.zeros(n)

        # 2. Semantic / TF-IDF char n-gram cosine similarity
        if self._vectorizer is not None and self._tfidf_matrix is not None:
            q_vec = self._vectorizer.transform([effective_query])
            sem_scores = cosine_similarity(q_vec, self._tfidf_matrix).ravel()
        else:
            sem_scores = np.zeros(n)

        # 3. Reciprocal Rank Fusion (RRF)
        bm25_order = np.argsort(-bm25_norm)
        sem_order = np.argsort(-sem_scores)
        bm25_ranks = np.empty(n, dtype=int)
        sem_ranks = np.empty(n, dtype=int)
        bm25_ranks[bm25_order] = np.arange(1, n + 1)
        sem_ranks[sem_order] = np.arange(1, n + 1)

        k = cfg.rrf_k
        rrf_scores = np.zeros(n, dtype=float)
        if cfg.method == "bm25":
            combined = bm25_norm
        elif cfg.method == "semantic_tfidf":
            combined = sem_scores
        else:
            rrf_raw = cfg.bm25_weight * (1.0 / (k + bm25_ranks)) + cfg.semantic_weight * (
                1.0 / (k + sem_ranks)
            )
            max_rrf = float(rrf_raw.max()) if rrf_raw.size else 1.0
            rrf_scores = rrf_raw / max_rrf if max_rrf > 0 else rrf_raw
            # Blend normalized magnitude with RRF so irrelevant queries still get low absolute relevance
            magnitude = cfg.bm25_weight * bm25_norm + cfg.semantic_weight * sem_scores
            combined = 0.55 * magnitude + 0.45 * rrf_scores * np.clip(magnitude * 2.2, 0.0, 1.0)

        # 4. Optional lightweight reranking (exact token & code coverage boost)
        if cfg.enable_reranking and query_tokens:
            q_set = set(query_tokens)
            for idx, doc_tokens in enumerate(self._tokenized_corpus):
                if not doc_tokens:
                    continue
                overlap = len(q_set.intersection(doc_tokens)) / max(1, min(len(q_set), 10))
                # Exact uppercase code match (e.g. SP-1001, IMO-923)
                codes = re.findall(r"\b[A-Z]{2,6}-\d{2,6}\b", query)
                code_bonus = 0.25 if codes and any(code in self.chunks[idx].text for code in codes) else 0.0
                combined[idx] = min(1.0, float(combined[idx]) * 0.78 + overlap * 0.22 + code_bonus)

        top_indices = np.argsort(-combined)[: cfg.top_k]
        results: list[RetrievedPassage] = []
        for idx in top_indices:
            score = float(combined[idx])
            if score < cfg.min_relevance_threshold and results:
                continue
            chunk = self.chunks[int(idx)]
            results.append(
                RetrievedPassage(
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    filename=chunk.filename,
                    page_number=chunk.page_number,
                    text=chunk.text,
                    original_language=chunk.language,
                    relevance_score=round(score, 4),
                    bm25_score=round(float(bm25_norm[idx]), 4),
                    semantic_score=round(float(sem_scores[idx]), 4),
                    rrf_score=round(float(rrf_scores[idx]), 4),
                    retrieval_method=cfg.method,
                )
            )
        return results
