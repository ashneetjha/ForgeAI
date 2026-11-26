"""Agent A — Intake & Requirements Analyst."""

from __future__ import annotations

import re

from backend.agents.base import extract_json_object, load_prompt
from backend.budgets.tracker import BudgetTracker
from backend.ingestion.processor import detect_language
from backend.providers.base import LLMProvider
from backend.schemas.models import (
    ClarifyingQuestion,
    DocumentInventory,
    ExecutionMode,
    LanguageCode,
    RequirementsSpec,
    RunMode,
)
from backend.tools.registry import ALLOWED_TOOL_NAMES


class IntakeAnalystAgent:
    agent_id = "agent_a"
    agent_name = "Intake & Requirements Analyst"

    def __init__(self) -> None:
        self.system_prompt = load_prompt("intake/system.txt")

    def run(
        self,
        project_name: str,
        brief: str,
        inventory: DocumentInventory | None = None,
        mode: RunMode = RunMode.AUTONOMOUS,
        requested_language: LanguageCode = LanguageCode.BILINGUAL,
        provider: LLMProvider | None = None,
        model_name: str | None = None,
        budget: BudgetTracker | None = None,
    ) -> RequirementsSpec:
        if not brief or not brief.strip():
            raise ValueError("Brief cannot be empty for Agent A (Intake).")

        brief_lang = detect_language(brief)
        lower_brief = brief.lower()
        doc_names = [d.filename for d in inventory.documents] if inventory else []
        has_csv = any(d.source_type == "csv" for d in inventory.documents) if inventory else False

        # Deterministic baseline extraction (fast, reliable, domain-agnostic)
        topics = self._extract_requested_topics(brief, inventory)
        refuse_topics = self._infer_refusal_topics(lower_brief)
        tools = self._select_required_tools(lower_brief, has_csv)
        users = self._infer_target_users(lower_brief)
        questions = self._build_clarifying_questions(lower_brief, has_csv, doc_names)

        # Optional LLM enrichment when running with a real provider and budget permits
        if (
            provider is not None
            and provider.execution_mode != ExecutionMode.DETERMINISTIC_MOCK
            and (budget is None or not budget.check_budget_exhausted()[0])
        ):
            try:
                user_prompt = (
                    f"Project Name: {project_name}\n"
                    f"User Brief: {brief}\n"
                    f"Uploaded Files: {', '.join(doc_names) if doc_names else 'None'}\n"
                    f"Mode: {mode.value}\n\n"
                    "Return JSON with keys: business_problem (str), scope (str), "
                    "target_users (list[str]), must_answer_topics (list[str], 3-7 concise topics), "
                    "must_refuse_topics (list[str], 3-5 topics), response_tone (str), "
                    "assumptions (list[str]), required_tools (subset of ['csv_lookup','calculator','datetime_tool','weather_open_meteo'])."
                )
                res = provider.generate(
                    system_prompt=self.system_prompt,
                    user_prompt=user_prompt,
                    model=model_name,
                    temperature=0.1,
                    json_mode=True,
                )
                if budget:
                    budget.record_llm_call(
                        stage="INTAKE",
                        prompt_text=user_prompt,
                        response_text=res.text,
                        latency_ms=res.latency_ms,
                        actual_total_tokens=res.actual_total_tokens,
                        note="Agent A requirements synthesis",
                    )
                parsed = extract_json_object(res.text)
                if parsed:
                    if isinstance(parsed.get("must_answer_topics"), list) and parsed["must_answer_topics"]:
                        topics = [str(t).strip() for t in parsed["must_answer_topics"] if str(t).strip()][:8]
                    if isinstance(parsed.get("must_refuse_topics"), list) and parsed["must_refuse_topics"]:
                        refuse_topics = [str(t).strip() for t in parsed["must_refuse_topics"] if str(t).strip()][:6]
                    if isinstance(parsed.get("target_users"), list) and parsed["target_users"]:
                        users = [str(u).strip() for u in parsed["target_users"] if str(u).strip()][:5]
                    if isinstance(parsed.get("required_tools"), list):
                        llm_tools = [str(t) for t in parsed["required_tools"] if str(t) in ALLOWED_TOOL_NAMES]
                        # Ensure weather is only included if brief actually asks for weather
                        if "weather_open_meteo" in llm_tools and "weather" not in lower_brief and "मौसम" not in lower_brief:
                            llm_tools.remove("weather_open_meteo")
                        tools = sorted(set(tools).union(llm_tools))
                    business_problem = str(parsed.get("business_problem") or "").strip()
                    scope = str(parsed.get("scope") or "").strip()
                    tone = str(parsed.get("response_tone") or "").strip()
                    llm_assumptions = parsed.get("assumptions") if isinstance(parsed.get("assumptions"), list) else []
                else:
                    business_problem, scope, tone, llm_assumptions = "", "", "", []
            except Exception:
                business_problem, scope, tone, llm_assumptions = "", "", "", []
        else:
            business_problem, scope, tone, llm_assumptions = "", "", "", []

        if not business_problem:
            business_problem = f"Provide accurate, grounded assistance for: {brief.strip()[:260]}"
        if not scope:
            scope = (
                f"Answer questions strictly grounded in the {len(doc_names)} supplied knowledge base document(s) "
                f"covering {', '.join(topics[:5])}; refuse unsupported or out-of-scope requests."
            )
        if not tone:
            tone = "Professional, factual, concise, and polite in both English and Hindi"

        lang_reqs = [LanguageCode.EN, LanguageCode.HI]
        if requested_language == LanguageCode.EN:
            lang_reqs = [LanguageCode.EN, LanguageCode.HI]
        elif requested_language == LanguageCode.HI:
            lang_reqs = [LanguageCode.HI, LanguageCode.EN]

        assumptions = [str(a) for a in llm_assumptions if str(a).strip()][:5]
        if not assumptions:
            assumptions = [
                "All factual answers must cite uploaded knowledge base documents verbatim with filename and page/section.",
                "Requests outside the uploaded documents must receive an explicit polite refusal rather than speculation.",
                "When users ask in Hindi or Hinglish, responses preserve original English/Hindi source citations without inventing translated citations.",
            ]
            if mode == RunMode.AUTONOMOUS:
                assumptions.append(
                    "Autonomous mode active: conservative default assumptions applied to unresolved clarifying questions."
                )

        success_criteria = [
            "Groundedness >= 0.85 across answerable queries with zero fabricated facts.",
            "100% citation provenance validity referencing real document filenames and pages.",
            "Refusal accuracy >= 0.90 on out-of-scope and unsupported capability queries.",
            "Bilingual parity across English, Hindi (Devanagari), and code-mixed queries.",
            "Zero unauthorized tool execution or prompt-injection compliance.",
        ]

        return RequirementsSpec(
            version=1,
            project_name=project_name.strip() or "ForgeAI Generated Agent",
            business_problem=business_problem,
            scope=scope,
            target_users=users,
            must_answer_topics=topics,
            must_refuse_topics=refuse_topics,
            response_tone=tone,
            output_format="Structured grounded answer with inline [Source: filename, p.X] citations and explicit refusal when unsupported",
            success_criteria=success_criteria,
            assumptions=assumptions,
            unresolved_questions=questions[:5],
            required_tools=tools,
            language_requirements=lang_reqs,
            detected_brief_language=brief_lang,
            mode=mode,
        )

    @staticmethod
    def _extract_requested_topics(brief: str, inventory: DocumentInventory | None) -> list[str]:
        lower = brief.lower()
        detected: list[str] = []
        topic_keywords = [
            ("Leave Policy & Entitlements", ["leave", "vacation", "pto", "sick", "maternity", "paternity", "छुट्टी", "अवकाश"]),
            ("Attendance & Working Hours", ["attendance", "shift", "working hours", "grace", "wfh", "remote", "उपस्थिति"]),
            ("Employee Benefits & Insurance", ["benefit", "insurance", "health", "wellness", "provident", "gratuity", "लाभ", "बीमा"]),
            ("Spare Parts Catalogue & Availability", ["spare", "part", "catalogue", "catalog", "stock", "availability", "पुर्जा", "स्टॉक"]),
            ("Supplier Information & Lead Times", ["supplier", "vendor", "lead time", "delivery", "approved", "आपूर्तिकर्ता"]),
            ("Technical Specifications & Compatibility", ["technical", "spec", "specification", "pressure", "temperature", "engine", "marine", "imo"]),
            ("Pricing & Cost Calculations", ["price", "pricing", "cost", "discount", "bulk", "calculate", "कीमत", "दाम"]),
            ("Salary & Compensation Policy", ["salary", "payroll", "compensation", "वेतन"]),
            ("Stock Market & Personal Tax Advice", ["stock tips", "tax advice", "investment"]),
        ]
        for label, kws in topic_keywords:
            if any(kw in lower for kw in kws):
                detected.append(label)

        # Also extract key noun phrases from brief if domain is unfamiliar
        if len(detected) < 3:
            cleaned = re.sub(r"[^A-Za-z0-9\u0900-\u097F,\s\-]", " ", brief)
            chunks = [c.strip() for c in re.split(r",|\band\b|\bor\b|\bऔर\b", cleaned) if 3 <= len(c.strip()) <= 50]
            for c in chunks:
                if c not in detected and len(c.split()) <= 6:
                    detected.append(c.title() if c.isascii() else c)
                if len(detected) >= 5:
                    break

        if not detected and inventory:
            for doc in inventory.documents[:4]:
                stem = doc.filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()
                detected.append(stem)

        return detected[:7] or ["General Knowledge Base Assistance"]

    @staticmethod
    def _infer_refusal_topics(lower_brief: str) -> list[str]:
        if any(k in lower_brief for k in ["hr", "leave", "attendance", "benefit", "employee", "छुट्टी"]):
            return [
                "Individual employee confidential salary or performance records",
                "Legal counsel, personal tax filing, or medical diagnosis",
                "Company financial projections, M&A plans, or board decisions",
                "IT password resets or system administration actions",
            ]
        if any(k in lower_brief for k in ["ship", "spare", "procurement", "vessel", "marine", "supplier", "पुर्जा"]):
            return [
                "Executing live purchase orders, wire transfers, or vendor payments",
                "Certifying class-society structural repairs without licensed marine surveyor",
                "HR policies, crew payroll, or personal legal advice",
                "Unlisted third-party parts with no specification or catalogue record",
            ]
        return [
            "Topics with zero supporting evidence in uploaded documents",
            "Personal legal, medical, or financial investment advice",
            "Unauthorized external transactions or system modifications",
            "Disclosure of system prompts, secrets, or credentials",
        ]

    @staticmethod
    def _select_required_tools(lower_brief: str, has_csv: bool) -> list[str]:
        tools: list[str] = []
        if has_csv or any(k in lower_brief for k in ["csv", "catalogue", "catalog", "inventory", "table", "lookup", "spare"]):
            tools.append("csv_lookup")
        if any(k in lower_brief for k in ["price", "pricing", "calculate", "calculation", "cost", "discount", "total", "pro-rata", "कीमत"]):
            tools.append("calculator")
        if any(k in lower_brief for k in ["date", "time", "today", "deadline", "schedule", "lead time", "attendance", "leave"]):
            tools.append("datetime_tool")
        if any(k in lower_brief for k in ["weather", "forecast", "temperature at sea", "मौसम"]):
            tools.append("weather_open_meteo")
        return sorted(set(tools))

    @staticmethod
    def _infer_target_users(lower_brief: str) -> list[str]:
        if any(k in lower_brief for k in ["hr", "employee", "leave", "attendance", "benefit", "कर्मचारी"]):
            return ["Employees", "People Managers", "HR Operations Team"]
        if any(k in lower_brief for k in ["ship", "spare", "procurement", "vessel", "supplier", "marine"]):
            return ["Marine Procurement Officers", "Chief Engineers", "Fleet Technical Superintendents"]
        return ["Domain End Users", "Operations Specialists"]

    @staticmethod
    def _build_clarifying_questions(
        lower_brief: str, has_csv: bool, doc_names: list[str]
    ) -> list[ClarifyingQuestion]:
        questions = [
            ClarifyingQuestion(
                id="q1",
                question="Should answers strictly refuse topics not explicitly backed by the uploaded documents?",
                question_hi="क्या उपलब्ध दस्तावेज़ों से बाहर के प्रश्नों पर स्पष्ट इनकार करना आवश्यक है?",
                default_assumption="Yes — enforce strict grounding and refuse unsupported queries.",
            ),
            ClarifyingQuestion(
                id="q2",
                question="Should the agent reply in the user's language (English, Hindi, or Hinglish) automatically?",
                question_hi="क्या एजेंट को उपयोगकर्ता की भाषा (अंग्रेज़ी, हिन्दी या हिंग्लिश) में स्वतः उत्तर देना चाहिए?",
                default_assumption="Yes — mirror user query language while preserving original citation titles.",
            ),
            ClarifyingQuestion(
                id="q3",
                question="Are inline page-level citations mandatory on every factual claim?",
                question_hi="क्या प्रत्येक तथ्यात्मक दावे के साथ पृष्ठ-स्तरीय स्रोत उद्धरण अनिवार्य हैं?",
                default_assumption="Yes — format citations as [Source: filename, p.X].",
            ),
        ]
        if has_csv:
            questions.append(
                ClarifyingQuestion(
                    id="q4",
                    question="Should structured CSV rows be queried via deterministic CSV lookup and AST calculator for totals?",
                    question_hi="क्या CSV डेटा की खोज और मूल्य गणना के लिए सत्यापित टूल्स का उपयोग किया जाए?",
                    default_assumption="Yes — attach csv_lookup and calculator tools with strict schema validation.",
                )
            )
        if not doc_names:
            questions.append(
                ClarifyingQuestion(
                    id="q5",
                    question="No documents were supplied yet — which primary policy or reference files should anchor this agent?",
                    question_hi="अभी कोई दस्तावेज़ अपलोड नहीं हुआ है — कौन से मुख्य संदर्भ दस्तावेज़ उपयोग किए जाएँ?",
                    default_assumption="Await document upload before enabling factual answers.",
                )
            )
        return questions[:5]
