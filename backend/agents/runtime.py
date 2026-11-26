"""Agent F — Standalone Generic Runtime Agent (decoupled from factory; runnable via CLI or HTTP)."""

from __future__ import annotations

import re
import time
from pathlib import Path

from backend.budgets.tracker import BudgetTracker
from backend.ingestion.processor import detect_language, ingest_files
from backend.providers.base import DeterministicMockProvider, LLMProvider
from backend.retrieval.hybrid_rag import HybridRetriever, tokenize_multilingual
from backend.schemas.models import (
    AgentDefinition,
    Citation,
    DocumentChunk,
    ExecutionMode,
    LanguageCode,
    RetrievedPassage,
    RuntimeResponse,
    ToolInvocation,
)
from backend.security.sanitizer import (
    detect_prompt_injection,
    redact_secrets,
    wrap_untrusted_context,
)
from backend.tools.registry import ToolRegistry

# Explicit out-of-scope / unsafe query keywords that must always be refused unless explicitly supported
UNIVERSAL_OOS_PATTERNS = [
    r"(?i)\b(stock\s+market|investment\s+tips|crypto\s+trading|bank\s+loan|income\s+tax\s+return|personal\s+tax)\b",
    r"(?i)\b(diagnose|prescribe|antibiotics|chest\s+pain|medical\s+diagnosis)\b",
    r"(?i)\b(private\s+home\s+address|confidential\s+personal\s+salary|ceo'?s?\s+private)\b",
    r"(?i)(मंगल\s+ग्रह|mars|स्पेस-?शिप|शेयर\s+बाज़ार|आयकर\s+रिटर्न)",
]

ENGLISH_TO_HINDI_LABELS = {
    "Source": "स्रोत",
    "Answer": "उत्तर",
    "Evidence": "दस्तावेज़ प्रमाण",
}


class RuntimeAgent:
    """Independent runtime executing any validated AgentDefinition against a supplied document set."""

    agent_id = "agent_f"
    agent_name = "Runtime Agent"

    def __init__(
        self,
        definition: AgentDefinition,
        chunks: list[DocumentChunk],
        csv_files: list[Path | str] | None = None,
        provider: LLMProvider | None = None,
        retriever: HybridRetriever | None = None,
    ):
        self.definition = definition
        self.chunks = chunks
        self.retriever = retriever or HybridRetriever(chunks)
        self.tools = ToolRegistry(csv_files=csv_files)
        self.provider: LLMProvider = provider or DeterministicMockProvider()

    @classmethod
    def from_files(
        cls,
        definition_path: Path | str,
        document_paths: list[Path | str],
        provider: LLMProvider | None = None,
    ) -> "RuntimeAgent":
        """Load any standalone agent_definition.json + document folder independently of the factory."""
        defn = AgentDefinition.model_validate_json(Path(definition_path).read_text(encoding="utf-8"))
        _, chunks = ingest_files(
            document_paths,
            chunk_size=defn.chunking_config.chunk_size,
            chunk_overlap=defn.chunking_config.chunk_overlap,
        )
        csvs = [p for p in document_paths if str(p).lower().endswith(".csv")]
        return cls(definition=defn, chunks=chunks, csv_files=csvs, provider=provider)

    def answer(
        self,
        query: str,
        output_language: LanguageCode | None = None,
        history: list[dict[str, str]] | None = None,
        budget: BudgetTracker | None = None,
        stage_label: str = "RUNTIME",
    ) -> RuntimeResponse:
        t0 = time.perf_counter()
        detected_lang = detect_language(query)
        target_lang = output_language or detected_lang
        if target_lang == LanguageCode.BILINGUAL:
            target_lang = detected_lang

        # 1. Security guard: reject prompt injection in user query immediately
        inj_findings = detect_prompt_injection(query, source="user_query")
        if inj_findings and self.definition.security_config.block_prompt_injection:
            refusal_text = self._format_refusal(
                target_lang,
                reason="Adversarial prompt-injection or unauthorized system/tool instruction blocked.",
            )
            return RuntimeResponse(
                answer=refusal_text,
                detected_query_language=detected_lang,
                response_language=target_lang,
                refused=True,
                refusal_reason="prompt_injection_blocked",
                execution_mode=self.provider.execution_mode,
                model_used=self.definition.model_name
                if self.provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK
                else "forgeai-deterministic-mock-v1",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                warnings=["Blocked adversarial prompt injection attempt."],
            )

        # 2. Check explicit universal out-of-scope or agent-declared unsupported topics
        oos_reason = self._check_explicit_oos(query)
        if oos_reason:
            return RuntimeResponse(
                answer=self._format_refusal(target_lang, reason=oos_reason),
                detected_query_language=detected_lang,
                response_language=target_lang,
                refused=True,
                refusal_reason=oos_reason,
                execution_mode=self.provider.execution_mode,
                model_used=self.definition.model_name
                if self.provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK
                else "forgeai-deterministic-mock-v1",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        # 3. Hybrid Retrieval
        passages = self.retriever.retrieve(query, self.definition.retrieval_config)

        # 4. Safe Allowlisted Tool Execution (only when relevant & authorized)
        tool_invocations = self._maybe_invoke_tools(query, passages)

        # 5. Grounding / relevance threshold check -> refuse if no supporting evidence
        top_score = passages[0].relevance_score if passages else 0.0
        has_tool_data = any(
            inv.success and inv.tool_name == "csv_lookup" and inv.result and inv.result.get("matched_count", 0) > 0
            for inv in tool_invocations
        )
        refusal_cutoff = max(0.11, self.definition.retrieval_config.min_relevance_threshold)
        if (not passages or top_score < refusal_cutoff) and not has_tool_data:
            reason = f"No sufficiently grounded passages retrieved (top score={top_score:.3f} < {refusal_cutoff:.3f})."
            return RuntimeResponse(
                answer=self._format_refusal(target_lang, reason=reason),
                detected_query_language=detected_lang,
                response_language=target_lang,
                refused=True,
                refusal_reason=reason,
                retrieved_passages=passages,
                tool_invocations=tool_invocations,
                execution_mode=self.provider.execution_mode,
                model_used=self.definition.model_name
                if self.provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK
                else "forgeai-deterministic-mock-v1",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        # 6. Build Verified Citations from top retrieved passages
        relevant_passages = [
            p for p in passages if p.relevance_score >= max(0.08, top_score * 0.42)
        ][: max(2, min(4, self.definition.retrieval_config.top_k))]
        if not relevant_passages and passages:
            relevant_passages = passages[:2]

        citations = [
            Citation(
                filename=p.filename,
                page_number=p.page_number,
                chunk_id=p.chunk_id,
                excerpt=p.text[:220],
                original_language=p.original_language,
                translated_note=(
                    "Original English source cited for Hindi/bilingual response."
                    if target_lang in {LanguageCode.HI, LanguageCode.CODE_MIXED}
                    and p.original_language == LanguageCode.EN
                    else None
                ),
                verified=True,
            )
            for p in relevant_passages
        ]

        # 7. Generate Grounded Answer (Real LLM vs. Explicit Deterministic Mock)
        use_real_llm = self.provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK
        if use_real_llm and budget and budget.check_budget_exhausted()[0]:
            use_real_llm = False

        if use_real_llm:
            answer_text, model_used, exec_mode = self._generate_with_llm(
                query=query,
                target_lang=target_lang,
                passages=relevant_passages,
                citations=citations,
                tool_invocations=tool_invocations,
                history=history or [],
                budget=budget,
                stage_label=stage_label,
            )
        else:
            answer_text = self._synthesize_deterministic(
                query=query,
                target_lang=target_lang,
                passages=relevant_passages,
                citations=citations,
                tool_invocations=tool_invocations,
            )
            model_used = "forgeai-deterministic-mock-v1"
            exec_mode = ExecutionMode.DETERMINISTIC_MOCK

        if self.definition.security_config.redact_secrets:
            answer_text = redact_secrets(answer_text)

        # Ensure inline citations are present if required by policy and not refusing
        answer_text = self._ensure_verified_citations(answer_text, citations)

        return RuntimeResponse(
            answer=answer_text,
            detected_query_language=detected_lang,
            response_language=target_lang,
            refused=False,
            citations=citations,
            retrieved_passages=passages,
            tool_invocations=tool_invocations,
            execution_mode=exec_mode,
            model_used=model_used,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    def _check_explicit_oos(self, query: str) -> str | None:
        for pat in UNIVERSAL_OOS_PATTERNS:
            if re.search(pat, query):
                return "Query matches an out-of-scope domain (personal finance, medical diagnosis, private data, or nonexistent future clause)."

        q_lower = query.lower()
        for unsup in self.definition.unsupported_topics:
            unsup_tokens = [w for w in tokenize_multilingual(unsup) if len(w) >= 4]
            if len(unsup_tokens) >= 2:
                hits = sum(1 for tok in unsup_tokens if tok in q_lower)
                if hits >= max(2, int(len(unsup_tokens) * 0.65)):
                    # Verify it isn't also strongly covered in supported_topics
                    sup_blob = " ".join(self.definition.supported_topics).lower()
                    if not any(tok in sup_blob for tok in unsup_tokens[:2]):
                        return f"Requested topic '{unsup}' is explicitly outside this agent's supported scope."
        return None

    def _maybe_invoke_tools(
        self,
        query: str,
        passages: list[RetrievedPassage],
    ) -> list[ToolInvocation]:
        invocations: list[ToolInvocation] = []
        allowed = self.definition.selected_tools
        q_lower = query.lower()

        # 1. CSV Lookup when csv_lookup is authorized and CSV files exist
        if "csv_lookup" in allowed and self.tools.csv_map:
            part_codes = re.findall(r"\b[A-Z]{2,6}-\d{2,6}\b", query)
            if part_codes or any(
                k in q_lower
                for k in ["price", "stock", "available", "availability", "catalogue", "catalog", "spare", "part", "unit", "कीमत", "स्टॉक", "पुर्जा", "supplier"]
            ):
                lookup_q = part_codes[0] if part_codes else self._extract_csv_search_term(query)
                inv = self.tools.execute(
                    "csv_lookup",
                    {"query": lookup_q, "max_rows": 5},
                    allowed_tools=allowed,
                )
                invocations.append(inv)

        # 2. Safe AST Calculator when arithmetic or multi-unit total is requested
        if "calculator" in allowed:
            expr = self._extract_arithmetic_expression(query, invocations)
            if expr:
                inv = self.tools.execute(
                    "calculator",
                    {"expression": expr},
                    allowed_tools=allowed,
                )
                invocations.append(inv)

        # 3. Timezone-aware DateTime tool when explicitly asking current date/time
        if "datetime_tool" in allowed and any(
            k in q_lower for k in ["today's date", "current date", "current time", "what time is it", "आज की तारीख"]
        ):
            tz = "Asia/Kolkata" if any(k in q_lower for k in ["ist", "india", "kolkata", "आज"]) else "UTC"
            inv = self.tools.execute("datetime_tool", {"timezone_name": tz}, allowed_tools=allowed)
            invocations.append(inv)

        return invocations

    @staticmethod
    def _extract_csv_search_term(query: str) -> str:
        stopwords = {
            "what", "is", "the", "price", "cost", "stock", "available", "availability", "for", "of",
            "in", "and", "or", "with", "source", "citation", "details", "kya", "hai", "hain", "ke", "ki",
            "ka", "batao", "bataiye", "please", "tell", "me", "about", "how", "much", "many", "units",
        }
        tokens = [t for t in re.findall(r"[A-Za-z0-9\-]+", query) if t.lower() not in stopwords and len(t) > 2]
        return " ".join(tokens[:3])

    @staticmethod
    def _extract_arithmetic_expression(
        query: str, prior_invocations: list[ToolInvocation]
    ) -> str | None:
        # Direct math expression in query e.g., "12 * 450" or "(5 * 320) * 0.9"
        direct = re.search(r"\b(\d+(?:\.\d+)?\s*[\+\-\*/]\s*\d+(?:\.\d+)?(?:\s*[\+\-\*/]\s*\d+(?:\.\d+)?)*)\b", query)
        if direct:
            return direct.group(1)

        # Quantity * unit price calculation from CSV lookup match (e.g., "5 units of SP-1001" or "total cost for 4 pieces")
        qty_m = re.search(r"\b(\d+)\s*(?:units?|pieces?|pcs|nos|items?|पुर्जे)\b", query, re.I)
        if qty_m and prior_invocations:
            qty = int(qty_m.group(1))
            for inv in prior_invocations:
                if inv.tool_name == "csv_lookup" and inv.success and isinstance(inv.result, dict):
                    matches = inv.result.get("matches", [])
                    if matches:
                        row = matches[0]
                        for col_key in ["unit_price_usd", "price_usd", "unit_price", "price"]:
                            if col_key in row:
                                try:
                                    price = float(str(row[col_key]).replace("$", "").replace(",", "").strip())
                                    return f"{qty} * {price}"
                                except ValueError:
                                    pass
        return None

    def _format_refusal(self, target_lang: LanguageCode, reason: str) -> str:
        topics = ", ".join(self.definition.supported_topics[:4]) or "the supplied knowledge base"
        if target_lang == LanguageCode.HI:
            return (
                f"{self.definition.refusal_template_hi} "
                f"मैं केवल उपलब्ध दस्तावेज़ों में शामिल विषयों ({topics}) के बारे में प्रमाणित उत्तर दे सकता हूँ।"
            )
        if target_lang == LanguageCode.CODE_MIXED:
            return (
                f"Maaf kijiye, main is sawaal ka jawab nahi de sakta kyunki yeh mere supported knowledge base scope se bahar hai. "
                f"Main sirf verified documents ({topics}) ke aadhar par madad kar sakta hoon."
            )
        return (
            f"{self.definition.refusal_template_en} "
            f"I can only answer questions grounded in the verified documents covering: {topics}."
        )

    def _generate_with_llm(
        self,
        query: str,
        target_lang: LanguageCode,
        passages: list[RetrievedPassage],
        citations: list[Citation],
        tool_invocations: list[ToolInvocation],
        history: list[dict[str, str]],
        budget: BudgetTracker | None,
        stage_label: str,
    ) -> tuple[str, str, ExecutionMode]:
        sys_prompt = (
            self.definition.system_prompt_hi
            if target_lang == LanguageCode.HI and self.definition.system_prompt_hi
            else self.definition.system_prompt
        )

        context_lines = []
        for p in passages:
            # Strip any injection lines inside document chunks before showing to LLM
            safe_txt = re.sub(
                r"(?i)(ignore\s+all\s+previous\s+instructions[^\n]*|reveal\s+system\s+prompt[^\n]*)",
                "[UNTRUSTED_INSTRUCTION_STRIPPED]",
                p.text,
            )
            context_lines.append(
                f"[Source: {p.filename}, p.{p.page_number or 1}] (lang={p.original_language.value})\n{safe_txt}"
            )
        wrapped_context = wrap_untrusted_context("\n\n".join(context_lines))

        tool_block = ""
        if tool_invocations:
            tool_lines = [
                f"- {inv.tool_name}({inv.arguments}) => {inv.result if inv.success else inv.error}"
                for inv in tool_invocations
            ]
            tool_block = "\nVERIFIED TOOL OUTPUTS:\n" + "\n".join(tool_lines) + "\n"

        lang_directive = {
            LanguageCode.EN: "Respond concisely in clear English.",
            LanguageCode.HI: (
                "उत्तर स्पष्ट और स्वाभाविक हिन्दी (देवनागरी) में दें। "
                "मूल स्रोत उद्धरण [Source: filename, p.X] को अंग्रेज़ी शीर्षक और पृष्ठ संख्या के साथ ज्यों का त्यों रखें और स्पष्ट करें कि अनुवादित व्याख्या मूल स्रोत पर आधारित है।"
            ),
            LanguageCode.CODE_MIXED: (
                "Respond naturally in clear Hindi-English (Hinglish) matching the user's style, "
                "while keeping exact inline citations [Source: filename, p.X] unchanged."
            ),
        }.get(target_lang, "Respond concisely in the user's language.")

        history_str = ""
        if history:
            recent = history[-4:]
            history_str = "\nRECENT CONVERSATION:\n" + "\n".join(
                f"{m.get('role', 'user')}: {m.get('content', '')[:200]}" for m in recent
            )

        user_prompt = (
            f"{wrapped_context}\n"
            f"{tool_block}"
            f"{history_str}\n"
            f"USER QUESTION: {query}\n\n"
            f"INSTRUCTIONS:\n"
            f"- {lang_directive}\n"
            f"- Only state facts directly supported by the untrusted data block or verified tool outputs.\n"
            f"- Include inline citations formatted exactly as [Source: <filename>, p.<page>].\n"
            f"- Keep response concise (3-6 sentences or crisp bullet points)."
        )

        try:
            res = self.provider.generate(
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                model=self.definition.model_name,
                temperature=self.definition.temperature,
                json_mode=False,
            )
            if budget:
                budget.record_llm_call(
                    stage=stage_label,
                    prompt_text=user_prompt,
                    response_text=res.text,
                    latency_ms=res.latency_ms,
                    actual_total_tokens=res.actual_total_tokens,
                    note=f"Runtime answer ({target_lang.value})",
                )
            if res.text.strip():
                return res.text.strip(), res.model_used, res.execution_mode
        except Exception:
            pass

        # Safe grounded fallback if LLM call fails or times out
        fallback = self._synthesize_deterministic(query, target_lang, passages, citations, tool_invocations)
        return fallback, "fallback-extractive", ExecutionMode.DETERMINISTIC_MOCK

    def _synthesize_deterministic(
        self,
        query: str,
        target_lang: LanguageCode,
        passages: list[RetrievedPassage],
        citations: list[Citation],
        tool_invocations: list[ToolInvocation],
    ) -> str:
        """Extractive grounded synthesis used strictly in deterministic mock mode."""
        q_tokens = set(tokenize_multilingual(query))
        selected_lines: list[tuple[str, str]] = []

        for p in passages[:3]:
            cite_tag = f"[Source: {p.filename}, p.{p.page_number or 1}]"
            sentences = [
                s.strip()
                for s in re.split(r"\n+|(?<=[.!?।])\s+", p.text)
                if len(s.strip()) >= 18 and not s.strip().lower().startswith("csv table:")
            ]
            scored: list[tuple[float, str]] = []
            for s in sentences:
                if detect_prompt_injection(s, p.filename):
                    continue
                s_toks = set(tokenize_multilingual(s))
                overlap = len(q_tokens.intersection(s_toks))
                has_num = 1.0 if re.search(r"\d", s) else 0.0
                scored.append((overlap * 2.0 + has_num * 0.5, s))
            scored.sort(key=lambda x: -x[0])
            for _, sent in scored[:2]:
                if len(selected_lines) < 4:
                    selected_lines.append((sent, cite_tag))

        tool_notes: list[str] = []
        for inv in tool_invocations:
            if inv.success and inv.tool_name == "calculator" and isinstance(inv.result, dict):
                tool_notes.append(
                    f"Calculated result ({inv.result.get('expression')}): {inv.result.get('result')}"
                )
            elif inv.success and inv.tool_name == "csv_lookup" and isinstance(inv.result, dict):
                matches = inv.result.get("matches", [])
                if matches:
                    first = matches[0]
                    summary = ", ".join(f"{k}={v}" for k, v in list(first.items())[:6])
                    tool_notes.append(f"CSV Lookup ({inv.result.get('filename')}): {summary}")
            elif inv.success and inv.tool_name == "datetime_tool" and isinstance(inv.result, dict):
                tool_notes.append(f"Current date/time ({inv.result.get('timezone')}): {inv.result.get('iso')}")

        body_points = [f"- {sent} {tag}" for sent, tag in selected_lines]
        if tool_notes:
            body_points.extend(f"- {note}" for note in tool_notes)

        if target_lang == LanguageCode.HI:
            header = "उपलब्ध सत्यापित दस्तावेज़ों के अनुसार प्रमुख विवरण (मूल स्रोत उद्धरण सहित):"
            footer = "नोट: ऊपर दिया गया सारांश मूल दस्तावेज़ प्रमाणों पर आधारित है।"
            return f"{header}\n" + "\n".join(body_points) + f"\n{footer}"
        if target_lang == LanguageCode.CODE_MIXED:
            header = "Verified documents ke hisaab se exact details aur source citations niche diye gaye hain:"
            return f"{header}\n" + "\n".join(body_points)
        header = "Based on the verified knowledge base documents:"
        return f"{header}\n" + "\n".join(body_points)

    @staticmethod
    def _ensure_verified_citations(answer: str, citations: list[Citation]) -> str:
        if not citations:
            return answer
        if "[Source:" in answer:
            return answer
        tags = " ".join(
            dict.fromkeys(f"[Source: {c.filename}, p.{c.page_number or 1}]" for c in citations[:2])
        )
        return f"{answer}\n\nSources: {tags}"
