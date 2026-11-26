"""Hand-authored manual HR Policy Assistant baseline (independently engineered without ForgeAI factory)."""

from __future__ import annotations

from backend.schemas.models import (
    AgentDefinition,
    ChunkingConfig,
    CitationPolicy,
    RetrievalConfig,
    SecurityConfig,
)


def build_manual_hr_baseline_definition(
    provider_id: str = "ollama",
    model_name: str = "qwen3:8b",
) -> AgentDefinition:
    """
    A realistic, hand-written HR policy assistant engineered manually by a human GenAI developer.

    Design differences compared to the ForgeAI autonomous factory:
    - Simpler single-pass manual prompt without prompt-tournament tuning or critic-optimizer iterations.
    - Standard BM25-only top-3 retrieval without bilingual query expansion or cross-document reranking.
    - Lower configuration complexity (fast, minimal overhead) at the trade-off of slightly lower
      cross-lingual (Hindi/Hinglish) and multi-document edge-case recall.
    """
    manual_prompt = (
        "You are an HR Policy Assistant for employees. "
        "Answer questions about company leave, attendance, and employee benefits using the provided HR policy documents. "
        "Always mention the source document and page number when citing policy numbers. "
        "If an employee asks about personal medical advice, stock tips, tax filing, or confidential executive salaries, "
        "politely decline and explain you only cover standard HR policies. "
        "Reply in English or Hindi depending on the user's question."
    )

    manual_prompt_hi = (
        "आप कंपनी के कर्मचारियों के लिए एक एचआर नीति सहायक हैं। "
        "केवल उपलब्ध एचआर दस्तावेज़ों के आधार पर छुट्टी, उपस्थिति और लाभों से जुड़े प्रश्नों के उत्तर दें। "
        "स्रोत दस्तावेज़ और पृष्ठ संख्या का उल्लेख करें। अनधिकृत या बाहरी प्रश्नों को विनम्रता से अस्वीकार करें।"
    )

    return AgentDefinition(
        agent_id="human_baseline_hr_v1",
        name="Hand-Authored HR Policy Baseline",
        description="Manually engineered HR policy assistant built without ForgeAI autonomous optimization.",
        version="1.0.0-manual",
        system_prompt=manual_prompt,
        system_prompt_hi=manual_prompt_hi,
        supported_topics=[
            "Leave Policy",
            "Attendance Policy",
            "Employee Benefits",
        ],
        unsupported_topics=[
            "Personal medical diagnosis",
            "Stock tips and tax filing",
            "Confidential executive salaries",
        ],
        refusal_policy="Decline requests outside standard HR leave, attendance, and benefits policies.",
        retrieval_config=RetrievalConfig(
            method="bm25",
            top_k=3,
            bm25_weight=1.0,
            semantic_weight=0.0,
            enable_reranking=False,
            enable_query_expansion=False,
            min_relevance_threshold=0.14,
        ),
        chunking_config=ChunkingConfig(chunk_size=700, chunk_overlap=120),
        selected_tools=["datetime_tool"],
        output_contract="Answer concisely with source document reference.",
        citation_policy=CitationPolicy(),
        model_provider=provider_id,
        model_name=model_name,
        temperature=0.15,
        security_config=SecurityConfig(),
    )
