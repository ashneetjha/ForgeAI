"""Tests for Evaluation Dataset Generation (M4), Anti-Bias Judge (M5), and Critic-Optimizer <=3 Cap (M6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agents.architect import AgentArchitectAgent
from backend.agents.document_intelligence import DocumentIntelligenceAgent
from backend.agents.eval_designer import EvalDatasetDesignerAgent
from backend.agents.groundability import GroundabilityAnalystAgent
from backend.agents.intake import IntakeAnalystAgent
from backend.agents.judge import EvaluationJudgeAgent
from backend.agents.optimizer import OptimizerAgent
from backend.orchestration.engine import FactoryOrchestrator
from backend.schemas.models import (
    BudgetConfig,
    Citation,
    EvalCase,
    EvalCategory,
    ExecutionMode,
    LanguageCode,
    RetrievedPassage,
    RunMode,
    RuntimeResponse,
)
from backend.services.store import RunStore


def test_dataset_generation_minimum_20_and_multilingual(tmp_path: Path) -> None:
    doc = tmp_path / "leave.txt"
    doc.write_text(
        "Annual Leave: 21 working days per year with 10 days max carry-forward.\n"
        "Sick Leave: 12 working days per year; medical certificate required for >2 days.\n"
        "Casual Leave: 7 working days per year; max 3 consecutive days.\n"
        "Maternity Leave: 26 weeks paid leave.\n"
        "Paternity Leave: 15 working days paid leave.\n"
        "Working Hours: 9:30 AM to 6:30 PM IST with 15 minutes grace period.\n"
        "Health Insurance: INR 10 Lakhs family floater coverage from Day 1.\n"
        "Learning Stipend: INR 40,000 per financial year.\n",
        encoding="utf-8",
    )
    inv, chunks = DocumentIntelligenceAgent().run([doc])
    reqs = IntakeAnalystAgent().run("HR Policy", "Answer employee leave, attendance, and health insurance questions.", inv)
    ground = GroundabilityAnalystAgent().run(reqs, inv, chunks)
    ds = EvalDatasetDesignerAgent().run("r1", reqs, inv, chunks, ground, min_cases=20)

    assert ds.total_cases >= 20
    assert ds.answerable_count >= 10
    assert ds.out_of_scope_count == 5
    assert ds.edge_case_count == 5
    assert ds.hindi_or_codemixed_count >= 5
    assert all(c.verified_against_kb for c in ds.cases)


def test_judge_deterministic_citation_guard_cannot_be_overridden() -> None:
    judge = EvaluationJudgeAgent()
    case = EvalCase(
        id="c1",
        category=EvalCategory.ANSWERABLE,
        question="How many annual leave days are granted?",
        expected_behavior="State 21 working days with valid citation.",
        expected_facts=["21 working days"],
        expected_source_documents=["Leave_Policy_2026.pdf"],
        expected_pages=[1],
        refusal_required=False,
        language=LanguageCode.EN,
    )
    # Answer fabricates a non-existent filename in citation
    bad_resp = RuntimeResponse(
        answer="Employees receive 21 working days of annual leave [Source: Fake_Unverified_Doc.pdf, p.99].",
        refused=False,
        citations=[
            Citation(
                filename="Fake_Unverified_Doc.pdf",
                page_number=99,
                chunk_id="fake",
                excerpt="21 working days",
            )
        ],
        retrieved_passages=[
            RetrievedPassage(
                chunk_id="real_1",
                document_id="doc_1",
                filename="Leave_Policy_2026.pdf",
                page_number=1,
                text="Employees receive 21 working days of annual leave.",
                relevance_score=0.85,
            )
        ],
        execution_mode=ExecutionMode.DETERMINISTIC_MOCK,
    )
    scored = judge.score_case(
        case=case,
        response=bad_resp,
        valid_files={"Leave_Policy_2026.pdf"},
        valid_file_pages={("Leave_Policy_2026.pdf", 1)},
    )
    assert scored.deterministic_citation_valid is False
    assert scored.deterministic_override_applied is True
    assert scored.passed is False
    assert scored.citation_correctness <= 0.35


def test_optimizer_max_three_iterations_enforced(tmp_path: Path) -> None:
    # Optimizer rejects iteration > 3 directly
    opt = OptimizerAgent()
    inv, chunks = DocumentIntelligenceAgent().run([])
    reqs = IntakeAnalystAgent().run("Test", "General helper", inv)
    ground = GroundabilityAnalystAgent().run(reqs, inv, chunks)
    ag = AgentArchitectAgent().run(reqs, ground)
    with pytest.raises(ValueError):
        opt.propose_and_apply(ag, critic=None, iteration=4)  # type: ignore[arg-type]

    # Full pipeline with mock provider never exceeds 3 iterations
    doc = tmp_path / "policy.txt"
    doc.write_text(
        "Employees get 21 days Annual Leave and 12 days Sick Leave. Health insurance is INR 10 Lakhs.",
        encoding="utf-8",
    )
    store = RunStore(db_path=tmp_path / "test.db", artifacts_dir=tmp_path / "art")
    orch = FactoryOrchestrator(store=store)
    run = orch.create_run(
        project_name="Cap Test",
        brief="Answer leave and benefits questions.",
        file_paths=[doc],
        mode=RunMode.AUTONOMOUS,
        provider_id="mock",
        budget_config=BudgetConfig(max_iterations=3),
    )
    done = orch.execute_run(run.run_id, artifact_dir=tmp_path / "art" / run.run_id)
    assert len(done.optimization_history) <= 3
    assert done.final_scorecard is not None
