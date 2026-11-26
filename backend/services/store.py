"""SQLite + JSON artifact store with automatic discovery of committed demo artifacts."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from backend.config import settings
from backend.schemas.models import (
    BaselineComparisonReport,
    FactoryRunState,
    RegressionReport,
)


class RunStore:
    """Stores live FactoryRunState in SQLite + JSON artifacts and loads committed demo runs cleanly."""

    def __init__(self, db_path: Path | None = None, artifacts_dir: Path | None = None):
        self.db_path = db_path or settings.db_file
        self.artifacts_dir = artifacts_dir or settings.artifacts_path
        self._lock = threading.Lock()
        self._runs: dict[str, FactoryRunState] = {}
        self._init_db()
        self._load_all()

    def _init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS factory_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    state_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _load_all(self) -> None:
        # 1. Load committed demo runs from artifacts/demo_runs/*/run_state.json
        demo_dir = self.artifacts_dir / "demo_runs"
        if demo_dir.exists():
            for run_folder in sorted(demo_dir.iterdir()):
                state_file = run_folder / "run_state.json"
                if state_file.is_file():
                    try:
                        run = FactoryRunState.model_validate_json(
                            state_file.read_text(encoding="utf-8")
                        )
                        run.is_demo_artifact = True
                        # Attach committed baseline & regression artifacts if present
                        self._attach_committed_extras(run)
                        self._runs[run.run_id] = run
                    except Exception:
                        continue

        # 2. Load persisted SQLite runs (override or extend)
        with sqlite3.connect(str(self.db_path)) as conn:
            rows = conn.execute("SELECT state_json FROM factory_runs ORDER BY created_at DESC").fetchall()
            for (raw,) in rows:
                try:
                    run = FactoryRunState.model_validate_json(raw)
                    self._runs[run.run_id] = run
                except Exception:
                    continue

    def _attach_committed_extras(self, run: FactoryRunState) -> None:
        baseline_file = self.artifacts_dir / "baseline" / f"{run.run_id}_baseline_comparison.json"
        if not baseline_file.exists() and "hr" in run.run_id.lower():
            baseline_file = self.artifacts_dir / "baseline" / "hr_baseline_comparison.json"
        if baseline_file.is_file() and run.baseline_comparison is None:
            try:
                run.baseline_comparison = BaselineComparisonReport.model_validate_json(
                    baseline_file.read_text(encoding="utf-8")
                )
            except Exception:
                pass

        reg_dir = self.artifacts_dir / "regression"
        if reg_dir.exists() and not run.regression_reports:
            for rf in sorted(reg_dir.glob("*.json")):
                try:
                    rep = RegressionReport.model_validate_json(rf.read_text(encoding="utf-8"))
                    if rep.run_id == run.run_id:
                        run.regression_reports.append(rep)
                except Exception:
                    continue

    def reload_committed_demos(self) -> None:
        with self._lock:
            self._load_all()

    def save(self, run: FactoryRunState, write_artifact_dir: Path | None = None) -> None:
        with self._lock:
            self._runs[run.run_id] = run
            state_json = run.model_dump_json(indent=2)
            with sqlite3.connect(str(self.db_path)) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO factory_runs (run_id, created_at, updated_at, status, state_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (run.run_id, run.created_at, run.updated_at, run.status.value, state_json),
                )
                conn.commit()
            if write_artifact_dir is not None:
                self.export_artifacts(run, write_artifact_dir)

    def get(self, run_id: str) -> FactoryRunState | None:
        with self._lock:
            return self._runs.get(run_id)

    def list_runs(self) -> list[FactoryRunState]:
        with self._lock:
            runs = list(self._runs.values())
        runs.sort(key=lambda r: r.created_at, reverse=True)
        return runs

    def export_artifacts(self, run: FactoryRunState, target_dir: Path) -> dict[str, str]:
        """Write clean individual JSON artifacts for auditability and version control."""
        target_dir.mkdir(parents=True, exist_ok=True)
        written: dict[str, str] = {}

        def _dump(filename: str, payload: Any) -> None:
            if payload is None:
                return
            out = target_dir / filename
            if hasattr(payload, "model_dump_json"):
                out.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
            else:
                out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            written[filename] = str(out)

        _dump("requirements.json", run.requirements)
        _dump("human_checkpoint.json", run.human_checkpoint)
        _dump("document_inventory.json", run.document_inventory)
        _dump("groundability_report.json", run.groundability_report)
        _dump("agent_definition.json", run.agent_definition)
        _dump("prompt_tournament.json", run.prompt_tournament)
        _dump("evaluation_dataset.json", run.evaluation_dataset)
        _dump("initial_scorecard.json", run.initial_scorecard)
        _dump(
            "optimization_history.json",
            [it.model_dump() for it in run.optimization_history],
        )
        _dump("final_scorecard.json", run.final_scorecard)
        _dump("security_audit.json", run.security_audit)
        _dump("budget_report.json", run.budget_report)
        _dump("final_report.json", run.final_report)
        _dump("execution_trace.json", [s.model_dump() for s in run.stages])

        # Write generated prompts separately for easy reviewer inspection
        if run.agent_definition:
            prompts_out = {
                "system_prompt_en": run.agent_definition.system_prompt,
                "system_prompt_hi": run.agent_definition.system_prompt_hi,
                "refusal_policy": run.agent_definition.refusal_policy,
                "tournament_candidates": [
                    {
                        "candidate_id": c.candidate_id,
                        "strategy_name": c.strategy_name,
                        "composite_score": c.composite_score,
                        "system_prompt": c.system_prompt,
                    }
                    for c in (run.prompt_tournament.candidates if run.prompt_tournament else [])
                ],
            }
            _dump("generated_prompts.json", prompts_out)

        run.artifact_references = {k: Path(v).name for k, v in written.items()}
        _dump("run_state.json", run)
        return written


run_store = RunStore()
