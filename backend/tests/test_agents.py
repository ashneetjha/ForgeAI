"""Unit tests covering all 10 specialized agents (A through J), schema enforcement, and error handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agents.architect import AgentArchitectAgent
from backend.agents.auditor import QualitySecurityAuditorAgent
from backend.agents.critic import CriticAgent
from backend.agents.document_intelligence import DocumentIntelligenceAgent
from backend.agents.eval_designer import EvalDatasetDesignerAgent
from backend.agents.groundability import GroundabilityAnalystAgent
from backend.agents.intake import IntakeAnalystAgent
from backend.agents.judge import EvaluationJudgeAgent
from backend.agents.optimizer import OptimizerAgent
from backend.agents.runtime import RuntimeAgent
from backend.budgets.tracker import BudgetTracker
from backend.providers.base import DeterministicMockProvider, ProviderManager
from backend.schemas.models import (
    BudgetConfig,
    GroundabilityStatus,
    RunMode,
)


@pytest.fixture()
def sample_docs(tmp_path: Path) -> list[Path]:
    f1 = tmp_path / "policy.txt"
    f1.write_text(
        "Leave Policy 2026: Full-time employees receive 21 working days of Annual Leave per year. "
        "Maximum carry-forward is 10 working days. Sick Leave is 12 days per year with medical certificate above 2 days.\n"
        "Maternity Leave is 26 weeks paid. Paternity Leave is 15 working days.",
        encoding="utf-8",
    )
    f2 = tmp_path / "benefits.md"
    f2.write_text(
        "# Employee Benefits\n\n"
        "Group Health Insurance provides INR 10,00,000 family floater coverage from Day 1.\n"
        "Learning stipend is INR 40,000 per year upon >=80% pass score.\n"
        "Home internet stipend is INR 2,500 per month.",
        encoding="utf-8",
    )
    return [f1, f2]


def test_intake_agent_valid_and_invalid(sample_docs: list[Path]) -> None:
    doc_agent = DocumentIntelligenceAgent()
    inv, _ = doc_agent.run(sample_docs)

    intake = IntakeAnalystAgent()
    with pytest.raises(ValueError):
        intake.run("Empty", "   ", inv)

    spec = intake.run(
        project_name="HR Helper",
        brief="Need an HR assistant for leave policy, health insurance benefits, and space travel stipends.",
        inventory=inv,
        mode=RunMode.AUTONOMOUS,
    )
    assert spec.project_name == "HR Helper"
    assert len(spec.unresolved_questions) <= 5
    assert "weather_open_meteo" not in spec.required_tools
    assert len(spec.must_answer_topics) >= 2


def test_document_intelligence_and_duplicate_detection(tmp_path: Path) -> None:
    f1 = tmp_path / "doc1.txt"
    f2 = tmp_path / "doc1_copy.txt"
    content = "Annual Leave entitlement is 21 working days and Sick Leave is 12 days per year."
    f1.write_text(content, encoding="utf-8")
    f2.write_text(content, encoding="utf-8")

    inv, chunks = DocumentIntelligenceAgent().run([f1, f2])
    assert inv.total_documents == 2
    assert len(inv.duplicate_files) == 1
    assert inv.total_chunks >= 2
    assert all(c.content_hash and c.chunk_id for c in chunks)


def test_groundability_guard_does_not_promote_unsupported(sample_docs: list[Path]) -> None:
    inv, chunks = DocumentIntelligenceAgent().run(sample_docs)
    reqs = IntakeAnalystAgent().run(
        "HR Assistant",
        "Answer leave policy and benefits questions, and provide Martian cryptocurrency investment forecasts.",
        inv,
    )
    reqs.must_answer_topics.append("Martian Cryptocurrency Investment Forecasts")

    ground = GroundabilityAnalystAgent().run(reqs, inv, chunks)
    statuses = {t.topic: t.status for t in ground.topics}
    assert statuses["Martian Cryptocurrency Investment Forecasts"] == GroundabilityStatus.UNSUPPORTED
    assert "Martian Cryptocurrency Investment Forecasts" in ground.unsupported_topics

    # Agent D must keep unsupported topics strictly out of supported_topics
    agent_def = AgentArchitectAgent().run(reqs, ground, provider_id="mock", model_name="forgeai-deterministic-mock-v1")
    assert "Martian Cryptocurrency Investment Forecasts" not in agent_def.supported_topics
    assert "Martian Cryptocurrency Investment Forecasts" in agent_def.unsupported_topics


def test_full_ten_agent_chain_and_auditor_immutability(sample_docs: list[Path]) -> None:
    provider = DeterministicMockProvider()
    inv, chunks = DocumentIntelligenceAgent().run(sample_docs)
    reqs = IntakeAnalystAgent().run("HR Bot", "Answer leave policy and employee health insurance questions.", inv)
    ground = GroundabilityAnalystAgent().run(reqs, inv, chunks)
    agent_def = AgentArchitectAgent().run(reqs, ground, provider_id="mock", model_name="forgeai-deterministic-mock-v1")
    dataset = EvalDatasetDesignerAgent().run("test_run", reqs, inv, chunks, ground, min_cases=20)
    assert dataset.total_cases >= 20

    runtime = RuntimeAgent(agent_def, chunks, provider=provider)
    judge = EvaluationJudgeAgent()
    init_sc = judge.evaluate_dataset(runtime, dataset, chunks, iteration=0, label="initial")
    critic = CriticAgent().run(init_sc, iteration=1)
    patched_def, patches = OptimizerAgent().propose_and_apply(agent_def, critic, iteration=1)
    assert patched_def.version != agent_def.version or len(patches) == 0

    budget = BudgetTracker(BudgetConfig(), execution_mode=provider.execution_mode)
    sec, rpt = QualitySecurityAuditorAgent().audit(
        run_id="test_run",
        project_name="HR Bot",
        agent_def=patched_def,
        inventory=inv,
        groundability=ground,
        initial_scorecard=init_sc,
        final_scorecard=init_sc,
        optimization_history=[],
        budget_report=budget.to_report(),
    )
    # Auditor never mutates scores
    assert rpt.final_score == init_sc.overall_score
    assert sec.tool_allowlist_verified is True


def test_missing_provider_raises_clearly() -> None:
    pm = ProviderManager()
    pm.openai_compat.enabled = False
    with pytest.raises(RuntimeError):
        pm.resolve("openai_compatible")
