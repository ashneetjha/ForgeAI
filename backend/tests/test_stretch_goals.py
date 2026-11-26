"""Tests for all 5 Optional Stretch Goals (S1 Tournament, S2 Budget, S3 Checkpoint, S4 Baseline, S5 Regression)."""

from __future__ import annotations

from pathlib import Path

from backend.budgets.tracker import BudgetTracker
from backend.orchestration.engine import FactoryOrchestrator
from backend.schemas.models import (
    ApproveRequirementsRequest,
    BudgetConfig,
    ExecutionMode,
    ReviseRequirementsRequest,
    RunMode,
    RunStatus,
)
from backend.services.store import RunStore


def _make_hr_doc(path: Path, annual_days: int = 21) -> Path:
    path.write_text(
        f"Annual Leave Policy: Employees receive {annual_days} working days of Annual Leave per year "
        "with a maximum carry-forward of 10 working days.\n"
        "Sick Leave Policy: Employees receive 12 working days of Sick Leave per year.\n"
        "Attendance Policy: Core hours are 9:30 AM to 6:30 PM IST with a 15 minutes grace period.\n"
        "Health Insurance: INR 10 Lakhs family floater coverage from Day 1.\n"
        "Learning Stipend: INR 40,000 per year for approved certifications.\n",
        encoding="utf-8",
    )
    return path


def test_s1_s3_s4_s5_end_to_end(tmp_path: Path) -> None:
    doc_v1 = _make_hr_doc(tmp_path / "HR_Policy.txt", annual_days=21)
    store = RunStore(db_path=tmp_path / "t.db", artifacts_dir=tmp_path / "art")
    orch = FactoryOrchestrator(store=store)

    # S3: Interactive mode pauses at HUMAN_CHECKPOINT
    run = orch.create_run(
        project_name="HR Stretch Test",
        brief="Build a bilingual HR assistant for leave, attendance, and health insurance benefits.",
        file_paths=[doc_v1],
        mode=RunMode.INTERACTIVE,
        provider_id="mock",
    )
    paused = orch.execute_run(run.run_id)
    assert paused.status == RunStatus.AWAITING_APPROVAL
    assert paused.human_checkpoint is not None
    assert paused.human_checkpoint.status == "pending"

    # Revise requirements & verify original is preserved
    revised = orch.revise_requirements(
        run.run_id,
        ReviseRequirementsRequest(
            response_tone="Warm, concise, bilingual HR advisor",
            reviewer_note="Adjusted tone for employees",
        ),
    )
    assert revised.human_checkpoint is not None
    assert revised.human_checkpoint.original_requirements.response_tone != "Warm, concise, bilingual HR advisor"
    assert revised.human_checkpoint.approved_requirements.response_tone == "Warm, concise, bilingual HR advisor"
    assert len(revised.human_checkpoint.human_edits) >= 1

    # Approve & resume full pipeline
    completed = orch.approve_and_resume(
        run.run_id,
        ApproveRequirementsRequest(
            approved_requirements=revised.requirements,
            reviewer_note="Approved for build",
            question_answers={"q1": "Yes"},
        ),
        background=False,
    )
    assert completed.status == RunStatus.COMPLETED

    # S1: Prompt Tournament ran 3 candidates & chose empirical winner
    assert completed.prompt_tournament is not None
    assert len(completed.prompt_tournament.candidates) == 3
    assert completed.prompt_tournament.winning_candidate_id in {
        c.candidate_id for c in completed.prompt_tournament.candidates
    }

    # S4: Factory vs. Human Baseline ran cleanly on HR scenario
    assert completed.baseline_comparison is not None
    assert completed.baseline_comparison.factory_metrics.total_cases >= 20
    assert completed.baseline_comparison.human_baseline_metrics.total_cases >= 20

    # S5: Document Regression Mode detects SHA-256 modification & added file without overwriting history
    orig_final_score = completed.final_scorecard.overall_score  # type: ignore[union-attr]
    v2_dir = tmp_path / "v2"
    v2_dir.mkdir()
    doc_v2 = _make_hr_doc(v2_dir / "HR_Policy.txt", annual_days=25)
    added = v2_dir / "Addendum.md"
    added.write_text("# Addendum\nMonsoon WFH allows 4 extra days.", encoding="utf-8")

    reg = orch.run_regression(completed.run_id, [doc_v2, added])
    diff_map = {d.filename: d.change_type for d in reg.document_diffs}
    assert diff_map["HR_Policy.txt"] == "modified"
    assert diff_map["Addendum.md"] == "added"
    # Historical scorecard preserved untouched
    reloaded = store.get(completed.run_id)
    assert reloaded is not None and reloaded.final_scorecard is not None
    assert reloaded.final_scorecard.overall_score == orig_final_score


def test_s2_budget_enforcement_and_early_stop() -> None:
    tracker = BudgetTracker(
        config=BudgetConfig(max_llm_calls=2, max_estimated_tokens=5000, max_iterations=3),
        execution_mode=ExecutionMode.DETERMINISTIC_MOCK,
    )
    tracker.record_llm_call("INTAKE", "hello " * 20, "world " * 20, latency_ms=12.0)
    assert tracker.check_budget_exhausted()[0] is False

    tracker.record_llm_call("JUDGE", "prompt " * 20, "resp " * 20, latency_ms=15.0)
    exhausted, reason = tracker.check_budget_exhausted()
    assert exhausted is True
    assert reason and "LLM call budget reached" in reason

    stop, _ = tracker.should_stop_optimization(next_iteration=1, current_score=0.75)
    assert stop is True
    report = tracker.to_report()
    assert report.early_stopped is True
    assert report.tokens_are_estimates is True
    assert report.estimated_api_cost_usd == 0.0
