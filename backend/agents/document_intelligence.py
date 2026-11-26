"""Agent B — Document Intelligence Analyst."""

from __future__ import annotations

from pathlib import Path

from backend.agents.base import load_prompt
from backend.ingestion.processor import ingest_files
from backend.schemas.models import DocumentChunk, DocumentInventory


class DocumentIntelligenceAgent:
    agent_id = "agent_b"
    agent_name = "Document Intelligence Analyst"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("document_intelligence/system.txt")

    def run(
        self,
        file_paths: list[Path | str],
        chunk_size: int = 700,
        chunk_overlap: int = 120,
    ) -> tuple[DocumentInventory, list[DocumentChunk]]:
        if not file_paths:
            return (
                DocumentInventory(
                    total_documents=0,
                    total_chunks=0,
                    languages_detected=[],
                    documents=[],
                    duplicate_files=[],
                    fingerprints={},
                ),
                [],
            )
        return ingest_files(file_paths, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
