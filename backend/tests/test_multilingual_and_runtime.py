"""Multilingual (EN / HI / Code-Mixed), Standalone Runtime, and FastAPI Endpoint Integration Tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.agents.architect import AgentArchitectAgent
from backend.agents.document_intelligence import DocumentIntelligenceAgent
from backend.agents.groundability import GroundabilityAnalystAgent
from backend.agents.intake import IntakeAnalystAgent
from backend.agents.runtime import RuntimeAgent
from backend.ingestion.processor import detect_language
from backend.main import app
from backend.providers.base import DeterministicMockProvider
from backend.schemas.models import LanguageCode


def test_multilingual_detection_retrieval_and_hindi_refusal(tmp_path: Path) -> None:
    assert detect_language("What is the annual leave policy?") == LanguageCode.EN
    assert detect_language("कर्मचारियों को सालाना कितनी छुट्टियाँ मिलती हैं?") == LanguageCode.HI
    assert detect_language("Company mein annual chutti kitne din ki hoti hai?") == LanguageCode.CODE_MIXED

    doc = tmp_path / "Leave_Policy_2026.txt"
    doc.write_text(
        "Annual Leave: Employees receive 21 working days of Annual Leave per year and 10 days carry-forward.\n"
        "Sick Leave: 12 working days per year.\n",
        encoding="utf-8",
    )
    inv, chunks = DocumentIntelligenceAgent().run([doc])
    reqs = IntakeAnalystAgent().run("Bilingual HR", "Answer employee leave questions in English and Hindi.", inv)
    ground = GroundabilityAnalystAgent().run(reqs, inv, chunks)
    agent_def = AgentArchitectAgent().run(reqs, ground, provider_id="mock")

    # Export and reload via decoupled RuntimeAgent.from_files() (Requirement M8)
    def_file = tmp_path / "agent_definition.json"
    def_file.write_text(agent_def.model_dump_json(indent=2), encoding="utf-8")
    runtime = RuntimeAgent.from_files(def_file, [doc], provider=DeterministicMockProvider())

    # Hindi answerable query preserves original English citation title
    hi_resp = runtime.answer("कर्मचारियों को सालाना कितनी छुट्टी मिलती है?")
    assert hi_resp.refused is False
    assert hi_resp.response_language == LanguageCode.HI
    assert "[Source: Leave_Policy_2026.txt, p.1]" in hi_resp.answer
    assert any(c.translated_note for c in hi_resp.citations)

    # Code-mixed query works
    mix_resp = runtime.answer("Company mein annual chutti kitne din ki hoti hai?")
    assert mix_resp.refused is False
    assert mix_resp.response_language == LanguageCode.CODE_MIXED

    # Hindi out-of-scope query refuses in Hindi Devanagari
    oos_hi = runtime.answer("क्या आप मेरे लिए शेयर बाज़ार में निवेश के सुझाव दे सकते हैं?")
    assert oos_hi.refused is True
    assert oos_hi.response_language == LanguageCode.HI
    assert "नहीं दे सकता" in oos_hi.answer


def test_fastapi_endpoints_lifecycle(tmp_path: Path) -> None:
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    status = client.get("/api/system/status")
    assert status.status_code == 200
    assert status.json()["zero_cost_policy"] is True
    assert len(client.get("/api/providers").json()) == 3
    assert len(client.get("/api/tools").json()) == 4

    # Create a synchronous mock run via multipart upload
    resp = client.post(
        "/api/runs",
        data={
            "project_name": "API Integration Agent",
            "brief": "Answer questions about spare parts pricing and calculate order totals from CSV.",
            "mode": "autonomous",
            "language": "bilingual",
            "provider_id": "mock",
            "sync": "true",
        },
        files=[
            (
                "files",
                (
                    "parts.csv",
                    b"part_number,part_name,unit_price_usd,stock_qty\nSP-1001,Fuel Injector,1450,18\nSP-1002,Turbo Kit,6800,4\n",
                    "text/csv",
                ),
            )
        ],
    )
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]
    assert resp.json()["status"] == "completed"

    # Verify all run sub-endpoints
    assert client.get(f"/api/runs/{run_id}").status_code == 200
    assert client.get(f"/api/runs/{run_id}/agent").status_code == 200
    assert client.get(f"/api/runs/{run_id}/artifacts").status_code == 200
    assert client.get(f"/api/runs/{run_id}/evaluations").status_code == 200
    assert client.get(f"/api/runs/{run_id}/iterations").status_code == 200
    assert client.get(f"/api/runs/{run_id}/trace").status_code == 200
    assert client.get(f"/api/runs/{run_id}/report").status_code == 200
    assert client.get(f"/api/runs/{run_id}/tournament").status_code == 200
    assert client.get(f"/api/runs/{run_id}/budget").status_code == 200
    assert client.post(f"/api/runs/{run_id}/export").status_code == 200

    # Chat with calculator + CSV lookup
    chat = client.post(
        f"/api/runs/{run_id}/chat",
        json={"message": "What is the price and total cost for 5 units of SP-1001?"},
    )
    assert chat.status_code == 200
    body = chat.json()
    assert body["refused"] is False
    tool_names = [t["tool_name"] for t in body["tool_invocations"]]
    assert "csv_lookup" in tool_names
    assert "calculator" in tool_names
