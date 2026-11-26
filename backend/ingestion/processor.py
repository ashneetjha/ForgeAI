"""Multilingual document ingestion for PDF, TXT, MD, and CSV with provenance & hashing."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from pathlib import Path
from typing import Any

import pymupdf

from backend.schemas.models import DocumentChunk, DocumentInventory, DocumentRecord, LanguageCode

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
LATIN_RE = re.compile(r"[A-Za-z]")
HINGLISH_MARKERS = {
    "kya", "kitne", "kitna", "kaise", "hai", "hain", "mein", "me", "ka", "ki", "ke",
    "chutti", "chuttiyan", "vetan", "batao", "bataiye", "milta", "milti", "karna",
    "hota", "hoti", "chahiye", "niyam", "niti", "bima", "swasthya", "saman", "daam",
    "kimat", "jahaj", "purza", "kab", "kahan", "kyun", "nahi", "nahin", "aur", "ya",
    "kitni", "din", "mahina", "saal", "rupaye", "bata", "dijiye", "krpya", "kripya",
}


def detect_language(text: str) -> LanguageCode:
    """Detect English, Hindi (Devanagari), or Hindi-English code-mixed text."""
    if not text or not text.strip():
        return LanguageCode.EN
    dev_chars = len(DEVANAGARI_RE.findall(text))
    lat_chars = len(LATIN_RE.findall(text))
    total = dev_chars + lat_chars
    if total == 0:
        return LanguageCode.EN
    dev_ratio = dev_chars / total
    if dev_ratio >= 0.45:
        if lat_chars >= 12 and (lat_chars / total) >= 0.25:
            return LanguageCode.CODE_MIXED
        return LanguageCode.HI
    if dev_ratio >= 0.10:
        return LanguageCode.CODE_MIXED

    # Check Romanized Hindi (Hinglish) markers
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    if tokens:
        hinglish_hits = sum(1 for t in tokens if t in HINGLISH_MARKERS)
        if hinglish_hits >= 2 and (hinglish_hits / len(tokens)) >= 0.2:
            return LanguageCode.CODE_MIXED
    return LanguageCode.EN


def normalize_text(text: str) -> str:
    """Normalize whitespace while preserving Devanagari Unicode sequences."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _extract_pdf(path: Path) -> list[tuple[int, str]]:
    pages: list[tuple[int, str]] = []
    with pymupdf.open(str(path)) as doc:
        for idx, page in enumerate(doc, start=1):
            txt = normalize_text(page.get_text("text") or "")
            if txt:
                pages.append((idx, txt))
    return pages


def _extract_text_or_md(path: Path) -> list[tuple[int, str]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    txt = normalize_text(raw)
    return [(1, txt)] if txt else []


def _extract_csv(path: Path) -> tuple[list[tuple[int, str]], list[str], int]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    headers = list(reader.fieldnames or [])
    rows = list(reader)
    if not headers:
        return [], [], 0

    # Group rows into readable page-like blocks (12 rows per block) for retrieval provenance
    blocks: list[tuple[int, str]] = []
    block_size = 12
    for start in range(0, max(1, len(rows)), block_size):
        chunk_rows = rows[start : start + block_size]
        lines = [f"CSV Table: {path.name} | Columns: {', '.join(headers)}"]
        for r_idx, row in enumerate(chunk_rows, start=start + 1):
            formatted = " | ".join(f"{k}: {v}" for k, v in row.items() if k is not None)
            lines.append(f"Row {r_idx}: {formatted}")
        blocks.append((start // block_size + 1, "\n".join(lines)))
    return blocks, headers, len(rows)


def _chunk_text(
    text: str,
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> list[str]:
    if len(text) <= chunk_size:
        return [text]
    chunks: list[str] = []
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current)
            if len(para) <= chunk_size:
                overlap = current[-chunk_overlap:] if chunk_overlap and current else ""
                current = f"{overlap}\n{para}".strip() if overlap else para
            else:
                # Hard-split long paragraph by sentence / char window
                step = max(100, chunk_size - chunk_overlap)
                for i in range(0, len(para), step):
                    piece = para[i : i + chunk_size].strip()
                    if piece:
                        chunks.append(piece)
                current = ""
    if current:
        chunks.append(current)
    return chunks


def _extract_entities_and_facts(text: str, filename: str) -> tuple[list[str], list[str], str]:
    """Deterministic entity, fact, and document-type extraction."""
    lower = f"{filename.lower()} {text[:1500].lower()}"
    if any(k in lower for k in ["leave", "attendance", "benefit", "hr", "employee", "payroll", "छुट्टी", "उपस्थिति"]):
        doc_class = "hr_policy"
    elif any(k in lower for k in ["spare", "vessel", "ship", "supplier", "procurement", "part_number", "marine", "imo", "catalog"]):
        doc_class = "procurement_technical"
    elif filename.lower().endswith(".csv"):
        doc_class = "structured_catalogue"
    else:
        doc_class = "domain_document"

    # Extract notable capitalized phrases, codes (e.g. SP-1042, ISO-9001), numbers/percentages
    code_entities = re.findall(r"\b[A-Z]{2,6}-\d{2,6}\b", text)
    titled = re.findall(r"\b(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", text)
    entities: list[str] = []
    seen_e: set[str] = set()
    for item in code_entities + titled:
        if item not in seen_e and len(item) >= 3:
            seen_e.add(item)
            entities.append(item)
        if len(entities) >= 18:
            break

    # Extract concise factual sentences (containing numbers, policy terms, or key statements)
    sentences = re.split(r"(?<=[.!?।])\s+|\n", text)
    facts: list[str] = []
    for sent in sentences:
        s = sent.strip()
        if 25 <= len(s) <= 220 and (
            re.search(r"\d", s)
            or any(
                kw in s.lower()
                for kw in [
                    "must", "entitled", "eligible", "policy", "days", "hours", "price", "usd",
                    "inr", "lead time", "supplier", "warranty", "covered", "requires", "छुट्टी", "दिन", "पात्र",
                ]
            )
        ):
            facts.append(s)
        if len(facts) >= 14:
            break

    return entities, facts, doc_class


def ingest_files(
    file_paths: list[Path | str],
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> tuple[DocumentInventory, list[DocumentChunk]]:
    """Ingest PDF/TXT/MD/CSV files into validated DocumentInventory + DocumentChunks."""
    records: list[DocumentRecord] = []
    all_chunks: list[DocumentChunk] = []
    seen_hashes: dict[str, str] = {}
    duplicate_files: list[str] = []
    fingerprints: dict[str, str] = {}
    languages_set: set[LanguageCode] = set()

    for idx, raw_path in enumerate(file_paths, start=1):
        path = Path(raw_path)
        if not path.exists() or not path.is_file():
            continue
        ext = path.suffix.lower().lstrip(".")
        raw_bytes = path.read_bytes()
        content_hash = sha256_bytes(raw_bytes)
        doc_id = f"doc_{idx:02d}_{content_hash[:8]}"
        fingerprints[path.name] = content_hash

        duplicate_of: str | None = None
        if content_hash in seen_hashes:
            duplicate_of = seen_hashes[content_hash]
            duplicate_files.append(path.name)
        else:
            seen_hashes[content_hash] = path.name

        warnings: list[str] = []
        extra_meta: dict[str, Any] = {}
        pages: list[tuple[int, str]] = []

        try:
            if ext == "pdf":
                pages = _extract_pdf(path)
            elif ext in {"txt", "md"}:
                pages = _extract_text_or_md(path)
            elif ext == "csv":
                pages, headers, row_count = _extract_csv(path)
                extra_meta = {"csv_headers": headers, "row_count": row_count, "csv_path": str(path)}
            else:
                warnings.append(f"Unsupported extension .{ext}; skipped.")
                continue
        except Exception as exc:
            warnings.append(f"Extraction error: {exc}")
            pages = []

        full_text = "\n\n".join(txt for _, txt in pages)
        doc_lang = detect_language(full_text)
        languages_set.add(doc_lang)
        entities, facts, doc_class = _extract_entities_and_facts(full_text, path.name)

        doc_chunks: list[DocumentChunk] = []
        for page_num, page_text in pages:
            pieces = _chunk_text(page_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            for c_idx, piece in enumerate(pieces, start=1):
                chunk_lang = detect_language(piece)
                chunk_id = f"{doc_id}_p{page_num}_c{c_idx}"
                doc_chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        document_id=doc_id,
                        filename=path.name,
                        page_number=page_num,
                        text=piece,
                        content_hash=sha256_text(piece)[:16],
                        language=chunk_lang,
                        source_type=ext,
                        char_count=len(piece),
                        metadata=extra_meta,
                    )
                )

        if not doc_chunks:
            warnings.append("No readable text extracted from document.")

        quality_score = 1.0
        if not doc_chunks:
            quality_score = 0.2
        elif len(full_text) < 120:
            quality_score = 0.65
            warnings.append("Very short document content; limited factual coverage.")
        if duplicate_of:
            quality_score = min(quality_score, 0.7)
            warnings.append(f"Duplicate of {duplicate_of}")

        records.append(
            DocumentRecord(
                document_id=doc_id,
                filename=path.name,
                source_type=ext,
                content_hash=content_hash,
                size_bytes=len(raw_bytes),
                page_count=len(pages),
                chunk_count=len(doc_chunks),
                language=doc_lang,
                classification=doc_class,
                quality_score=round(quality_score, 2),
                entities=entities,
                extracted_facts=facts,
                duplicate_of=duplicate_of,
                warnings=warnings,
            )
        )
        all_chunks.extend(doc_chunks)

    inventory = DocumentInventory(
        total_documents=len(records),
        total_chunks=len(all_chunks),
        languages_detected=sorted(languages_set, key=lambda x: x.value),
        documents=records,
        duplicate_files=duplicate_files,
        fingerprints=fingerprints,
    )
    return inventory, all_chunks
