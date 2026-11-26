"""Document ingestion, extraction, language detection, and chunking."""

from backend.ingestion.processor import (
    detect_language,
    ingest_files,
    normalize_text,
)

__all__ = ["detect_language", "ingest_files", "normalize_text"]
