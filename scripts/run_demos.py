#!/usr/bin/env python3
"""Execute both required end-to-end ForgeAI demonstrations + HR baseline + Document Regression and commit artifacts."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import settings  # noqa: E402
from backend.orchestration.engine import FactoryOrchestrator  # noqa: E402
from backend.schemas.models import (  # noqa: E402
    ApproveRequirementsRequest,
    BudgetConfig,
    LanguageCode,
    RunMode,
)
from backend.services.store import RunStore  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run both ForgeAI end-to-end demonstrations.")
    parser.add_argument("--provider", default="auto", choices=["auto", "ollama", "mock"])
    parser.add_argument("--model", default=None)
    args = parser.parse_args()

    # Ensure demo data exists
    hr_dir = settings.demo_data_path / "hr_policy"
    hr_v2_dir = settings.demo_data_path / "hr_policy_v2"
    ship_dir = settings.demo_data_path / "ship_procurement"
    if not hr_dir.exists() or not ship_dir.exists():
        import scripts.generate_demo_data as gen

        gen.generate_hr_policy_data()
        gen.generate_ship_procurement_data()

    store = RunStore()
    orch = FactoryOrchestrator(store=store)

    # ------------------------------------------------------------------
    # DEMO 1: HR Policy Assistant (Interactive checkpoint -> approve -> full pipeline + S4 Baseline + S5 Regression)
    # ------------------------------------------------------------------
    print("\n=== DEMO 1: HR Policy Assistant ===")
    hr_files = sorted(
        p for p in hr_dir.iterdir() if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".md", ".csv"}
    )
    hr_brief = (
        "Build a bilingual (English and Hindi) HR Policy Assistant for OceanTech employees that accurately answers "
        "questions on leave entitlements, attendance rules, hybrid WFH schedules, and employee health insurance & benefits. "
        "It must cite exact policy document names and page numbers, support Hindi and Hinglish queries, "
        "and strictly refuse personal medical advice, tax filing, stock tips, or confidential salary queries. "
        "Also note whether cryptocurrency bonus policy is supported."
    )
    hr_run = orch.create_run(
        run_id="hr_policy_demo",
        project_name="OceanTech HR Policy Assistant",
        brief=hr_brief,
        file_paths=hr_files,
        mode=RunMode.INTERACTIVE,
        requested_language=LanguageCode.BILINGUAL,
        provider_id=args.provider,
        model_name=args.model,
        budget_config=BudgetConfig(
            max_llm_calls=85,
            max_estimated_tokens=200000,
            max_iterations=3,
            target_overall_score=0.95,
            max_runtime_seconds=600,
        ),
    )
    # Pause at S3 Human Checkpoint
    hr_run = orch.execute_run(hr_run.run_id)
    assert hr_run.requirements is not None
    # Simulate realistic human reviewer refinement at S3 checkpoint
    revised_reqs = hr_run.requirements.model_copy(deep=True)
    if "Cryptocurrency Bonus Policy" not in revised_reqs.must_answer_topics:
        revised_reqs.must_answer_topics.append("Cryptocurrency Bonus Policy")
    revised_reqs.response_tone = "Empathetic, precise, policy-grounded, and bilingual (EN/HI)"

    hr_run = orch.approve_and_resume(
        hr_run.run_id,
        ApproveRequirementsRequest(
            approved_requirements=revised_reqs,
            reviewer_note="Verified HR scope; explicitly added unsupported topic check and bilingual tone requirement.",
            question_answers={
                "q1": "Yes, strictly refuse unsupported topics.",
                "q2": "Yes, answer in Hindi/English/Hinglish matching the employee.",
            },
        ),
        background=False,
    )
    # Persist Demo 1 artifacts to committed artifacts/demo_runs/hr_policy_demo/
    hr_run.is_demo_artifact = True
    # Store portable relative document paths for deployment
    hr_run.document_paths = [f"demo_data/hr_policy/{p.name}" for p in hr_files]
    hr_art_dir = settings.artifacts_path / "demo_runs" / "hr_policy_demo"
    store.save(hr_run, write_artifact_dir=hr_art_dir)

    # Save Stretch Goal S4 Baseline Comparison artifact
    if hr_run.baseline_comparison:
        base_out = settings.artifacts_path / "baseline" / "hr_baseline_comparison.json"
        base_out.parent.mkdir(parents=True, exist_ok=True)
        base_out.write_text(hr_run.baseline_comparison.model_dump_json(indent=2), encoding="utf-8")

    # Run Stretch Goal S5 Document Regression against hr_policy_v2
    print("\n--- Running Stretch Goal S5: HR Policy Document Regression (v1 -> v2) ---")
    hr_v2_files = sorted(
        p for p in hr_v2_dir.iterdir() if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".md", ".csv"}
    )
    reg_report = orch.run_regression(
        run_id=hr_run.run_id,
        updated_file_paths=hr_v2_files,
        save_to_dir=None,
    )
    reg_out = settings.artifacts_path / "regression" / "hr_policy_regression.json"
    reg_out.parent.mkdir(parents=True, exist_ok=True)
    reg_out.write_text(reg_report.model_dump_json(indent=2), encoding="utf-8")
    store.save(hr_run, write_artifact_dir=hr_art_dir)

    print(
        f"Demo 1 Complete: mode={hr_run.execution_mode.value}, "
        f"initial={hr_run.initial_scorecard.overall_score if hr_run.initial_scorecard else 0:.3f}, "
        f"final={hr_run.final_scorecard.overall_score if hr_run.final_scorecard else 0:.3f}, "
        f"passed={hr_run.final_scorecard.passed_cases if hr_run.final_scorecard else 0}/"
        f"{hr_run.final_scorecard.total_cases if hr_run.final_scorecard else 0}, "
        f"baseline_delta={hr_run.baseline_comparison.score_delta if hr_run.baseline_comparison else 0:+.3f}, "
        f"regression_diff={reg_report.score_difference:+.3f} (newly_broken={len(reg_report.newly_broken_cases)})"
    )

    # ------------------------------------------------------------------
    # DEMO 2: Ship-Spare Procurement Assistant (Autonomous Mode + CSV Lookup + Calculator + Cross-Doc)
    # ------------------------------------------------------------------
    print("\n=== DEMO 2: Ship-Spare Procurement Assistant ===")
    ship_files = sorted(
        p for p in ship_dir.iterdir() if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".md", ".csv"}
    )
    ship_brief = (
        "Create an autonomous Ship-Spare Procurement Assistant for marine procurement officers and chief engineers. "
        "It must look up spare parts availability, unit prices, and lead times from the CSV procurement catalogue, "
        "retrieve approved supplier certifications, bulk discounts, and warranty terms, verify technical specifications "
        "such as operating pressures and compatibility across PDFs, and calculate total order pricing accurately using the calculator tool. "
        "Support English, Hindi, and Hinglish queries. Refuse purchase-order execution, wire transfers, or structural repair sign-off."
    )
    ship_run = orch.create_run(
        run_id="ship_procurement_demo",
        project_name="Marine Fleet Ship-Spare Procurement Assistant",
        brief=ship_brief,
        file_paths=ship_files,
        mode=RunMode.AUTONOMOUS,
        requested_language=LanguageCode.BILINGUAL,
        provider_id=args.provider,
        model_name=args.model,
        budget_config=BudgetConfig(
            max_llm_calls=85,
            max_estimated_tokens=200000,
            max_iterations=3,
            target_overall_score=0.95,
            max_runtime_seconds=600,
        ),
    )
    ship_art_dir = settings.artifacts_path / "demo_runs" / "ship_procurement_demo"
    ship_run = orch.execute_run(
        ship_run.run_id,
        artifact_dir=ship_art_dir,
        run_baseline=False,
    )
    ship_run.is_demo_artifact = True
    ship_run.document_paths = [f"demo_data/ship_procurement/{p.name}" for p in ship_files]
    store.save(ship_run, write_artifact_dir=ship_art_dir)

    print(
        f"Demo 2 Complete: mode={ship_run.execution_mode.value}, "
        f"initial={ship_run.initial_scorecard.overall_score if ship_run.initial_scorecard else 0:.3f}, "
        f"final={ship_run.final_scorecard.overall_score if ship_run.final_scorecard else 0:.3f}, "
        f"passed={ship_run.final_scorecard.passed_cases if ship_run.final_scorecard else 0}/"
        f"{ship_run.final_scorecard.total_cases if ship_run.final_scorecard else 0}, "
        f"tools={ship_run.agent_definition.selected_tools if ship_run.agent_definition else []}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
