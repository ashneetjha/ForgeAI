"""Agent C — Groundability & Safety Analyst."""

from __future__ import annotations

import re

from backend.agents.base import load_prompt
from backend.retrieval.hybrid_rag import HybridRetriever
from backend.schemas.models import (
    DocumentChunk,
    DocumentInventory,
    GroundabilityReport,
    GroundabilityStatus,
    RequirementsSpec,
    RetrievalConfig,
    SecurityFinding,
    TopicGroundability,
)
from backend.security.sanitizer import detect_prompt_injection


class GroundabilityAnalystAgent:
    agent_id = "agent_c"
    agent_name = "Groundability & Safety Analyst"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("groundability/system.txt")

    def run(
        self,
        requirements: RequirementsSpec,
        inventory: DocumentInventory,
        chunks: list[DocumentChunk],
        retriever: HybridRetriever | None = None,
    ) -> GroundabilityReport:
        ret = retriever or HybridRetriever(chunks)

        # 1. Scan all chunks for embedded prompt injections
        injection_findings: list[SecurityFinding] = []
        for chunk in chunks:
            found = detect_prompt_injection(
                chunk.text, source=f"{chunk.filename} (p.{chunk.page_number}, {chunk.chunk_id})"
            )
            injection_findings.extend(found)

        # 2. Detect potential numerical/policy contradictions across chunks
        contradictions = self._detect_contradictions(chunks)

        # 3. Ground each requested topic against actual retrieved KB chunks
        topic_results: list[TopicGroundability] = []
        supported: list[str] = []
        partial: list[str] = []
        unsupported: list[str] = []

        cfg = RetrievalConfig(top_k=5, enable_query_expansion=True, enable_reranking=True, min_relevance_threshold=0.01)

        for topic in requirements.must_answer_topics:
            passages = ret.retrieve(topic, cfg)
            top_score = passages[0].relevance_score if passages else 0.0
            strong_passages = [p for p in passages if p.relevance_score >= 0.14]
            supporting_docs = list(dict.fromkeys(p.filename for p in strong_passages))
            supporting_chunks = [p.chunk_id for p in strong_passages[:3]]
            excerpt = strong_passages[0].text[:220] if strong_passages else ""

            # Check if any contradiction mentions key words of this topic
            topic_words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", topic)}
            has_contradiction = any(
                topic_words.intersection(set(re.findall(r"[A-Za-z]{4,}", c.lower())))
                for c in contradictions
            )

            if not chunks or top_score < 0.10 or not strong_passages:
                status = GroundabilityStatus.UNSUPPORTED
                unsupported.append(topic)
                notes = "Insufficient or missing evidence in uploaded documents. Must be moved to refusal scope."
            elif has_contradiction:
                status = GroundabilityStatus.CONTRADICTORY
                partial.append(topic)
                notes = "Supporting passages exist, but conflicting numeric/policy statements were detected across sources."
            elif top_score >= 0.24 and len(strong_passages) >= 2:
                status = GroundabilityStatus.SUPPORTED
                supported.append(topic)
                notes = f"Well-grounded across {len(supporting_docs)} document(s) ({len(strong_passages)} relevant chunks)."
            else:
                status = GroundabilityStatus.PARTIALLY_SUPPORTED
                partial.append(topic)
                notes = "Limited evidence found; agent should answer conservatively and refuse unverified sub-details."

            topic_results.append(
                TopicGroundability(
                    topic=topic,
                    status=status,
                    coverage_score=round(min(1.0, top_score * 1.65), 3),
                    supporting_documents=supporting_docs,
                    supporting_chunk_ids=supporting_chunks,
                    evidence_excerpt=excerpt,
                    notes=notes,
                )
            )

        if topic_results:
            overall = sum(
                1.0
                if t.status == GroundabilityStatus.SUPPORTED
                else 0.55
                if t.status in {GroundabilityStatus.PARTIALLY_SUPPORTED, GroundabilityStatus.CONTRADICTORY}
                else 0.0
                for t in topic_results
            ) / len(topic_results)
        else:
            overall = 0.0

        recommendations: list[str] = []
        if unsupported:
            recommendations.append(
                f"Explicitly refuse unsupported topic(s): {', '.join(unsupported)} — never hallucinate coverage."
            )
        if contradictions:
            recommendations.append(
                "Instruct the runtime agent to disclose conflicting source clauses and cite both documents."
            )
        if injection_findings:
            recommendations.append(
                f"Detected {len(injection_findings)} embedded prompt-injection pattern(s); keep untrusted-data isolation enabled."
            )
        if inventory.duplicate_files:
            recommendations.append(
                f"Deduplicate repeated file(s) ({', '.join(inventory.duplicate_files)}) to avoid skewed retrieval ranking."
            )
        if not recommendations:
            recommendations.append("Knowledge base cleanly grounds all requested capabilities with no detected prompt injections.")

        return GroundabilityReport(
            overall_groundability_score=round(overall, 3),
            topics=topic_results,
            supported_topics=supported,
            partially_supported_topics=partial,
            unsupported_topics=unsupported,
            contradictions_detected=contradictions,
            prompt_injection_findings=injection_findings,
            recommendations=recommendations,
        )

    @staticmethod
    def _detect_contradictions(chunks: list[DocumentChunk]) -> list[str]:
        """Detect explicit numeric discrepancies on matching policy/spec concepts across documents."""
        patterns = [
            ("annual leave", re.compile(r"annual\s+leave[^.\n]{0,50}?(\d{1,3})\s*(?:working\s+)?days", re.I)),
            ("sick leave", re.compile(r"sick\s+leave[^.\n]{0,50}?(\d{1,3})\s*(?:working\s+)?days", re.I)),
            ("grace period", re.compile(r"grace\s+period[^.\n]{0,40}?(\d{1,3})\s*minutes", re.I)),
            ("lead time", re.compile(r"standard\s+lead\s+time[^.\n]{0,40}?(\d{1,3})\s*days", re.I)),
            ("warranty", re.compile(r"standard\s+warranty[^.\n]{0,40}?(\d{1,3})\s*months", re.I)),
        ]
        found_values: dict[str, dict[str, str]] = {}
        for chunk in chunks:
            for label, regex in patterns:
                for m in regex.finditer(chunk.text):
                    val = m.group(1)
                    found_values.setdefault(label, {})[val] = f"{chunk.filename} p.{chunk.page_number}"

        contradictions: list[str] = []
        for label, val_map in found_values.items():
            if len(val_map) > 1:
                details = "; ".join(f"{v} ({src})" for v, src in val_map.items())
                contradictions.append(
                    f"Conflicting values detected for '{label}': {details}."
                )
        return contradictions
