"""Documented REST + SSE API endpoints for ForgeAI."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

from backend.config import settings
from backend.orchestration.engine import orchestrator
from backend.providers.base import provider_manager
from backend.schemas.models import (
    ApproveRequirementsRequest,
    BudgetConfig,
    ChatRequest,
    LanguageCode,
    RetrievalConfig,
    ReviseRequirementsRequest,
    RunMode,
)
from backend.security.sanitizer import validate_upload_file
from backend.services.store import run_store
from backend.tools.registry import ToolRegistry

router = APIRouter(prefix="/api", tags=["ForgeAI"])


def _upload_dir_for(run_id: str) -> Path:
    base = settings.db_file.parent / "uploads" / run_id
    base.mkdir(parents=True, exist_ok=True)
    return base


@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ForgeAI Autonomous Multi-Agent Factory",
        "environment": settings.forgeai_env,
        "runs_loaded": len(run_store.list_runs()),
    }


@router.get("/system/status")
def system_status() -> dict[str, Any]:
    providers = provider_manager.list_providers()
    runs = run_store.list_runs()
    completed = [r for r in runs if r.final_scorecard is not None]
    avg_score = (
        round(sum(r.final_scorecard.overall_score for r in completed if r.final_scorecard) / len(completed), 3)
        if completed
        else 0.0
    )
    total_cases = sum(r.final_scorecard.total_cases for r in completed if r.final_scorecard)
    passed_cases = sum(r.final_scorecard.passed_cases for r in completed if r.final_scorecard)
    failed_cases = sum(r.final_scorecard.failed_cases for r in completed if r.final_scorecard)
    total_llm_calls = sum(r.budget_report.llm_calls_used for r in runs if r.budget_report)
    total_tokens = sum(
        (r.budget_report.estimated_input_tokens + r.budget_report.estimated_output_tokens)
        for r in runs
        if r.budget_report
    )
    avg_improvement = (
        round(
            sum(
                (r.final_scorecard.overall_score - r.initial_scorecard.overall_score)
                for r in completed
                if r.final_scorecard and r.initial_scorecard
            )
            / len(completed),
            3,
        )
        if completed
        else 0.0
    )
    return {
        "status": "healthy",
        "zero_cost_policy": True,
        "hosted_free_tier_notice": (
            "Free-tier deployments may experience cold starts (~30s) and use ephemeral local storage. "
            "Committed demonstration runs remain permanently viewable without an API key."
        ),
        "providers": [p.model_dump() for p in providers],
        "tools_count": len(ToolRegistry.catalog()),
        "metrics": {
            "total_runs": len(runs),
            "agents_generated": sum(1 for r in runs if r.agent_definition is not None),
            "average_evaluation_score": avg_score,
            "total_evaluation_cases": total_cases,
            "passed_cases": passed_cases,
            "failed_cases": failed_cases,
            "average_optimization_improvement": avg_improvement,
            "total_llm_calls": total_llm_calls,
            "total_estimated_tokens": total_tokens,
        },
        "demo_datasets": _list_demo_datasets(),
    }


def _list_demo_datasets() -> list[dict[str, Any]]:
    datasets: list[dict[str, Any]] = []
    if settings.demo_data_path.exists():
        for folder in sorted(settings.demo_data_path.iterdir()):
            if folder.is_dir():
                files = [f.name for f in sorted(folder.iterdir()) if f.is_file() and f.suffix.lower() in {".pdf", ".txt", ".md", ".csv"}]
                if files:
                    datasets.append({"id": folder.name, "files": files})
    return datasets


@router.get("/providers")
def list_providers() -> list[dict[str, Any]]:
    return [p.model_dump() for p in provider_manager.list_providers()]


@router.get("/tools")
def list_tools() -> list[dict[str, Any]]:
    return ToolRegistry.catalog()


@router.post("/runs")
async def create_run(
    project_name: str = Form(...),
    brief: str = Form(...),
    mode: RunMode = Form(RunMode.AUTONOMOUS),
    language: LanguageCode = Form(LanguageCode.BILINGUAL),
    provider_id: str = Form("auto"),
    model_name: str | None = Form(None),
    demo_dataset: str | None = Form(None),
    max_llm_calls: int = Form(45),
    max_estimated_tokens: int = Form(120000),
    max_iterations: int = Form(3),
    retrieval_method: str = Form("hybrid_rrf"),
    top_k: int = Form(5),
    bm25_weight: float = Form(0.55),
    enable_reranking: bool = Form(True),
    enable_query_expansion: bool = Form(True),
    sync: bool = Form(False),
    files: list[UploadFile] = File(default=[]),
) -> dict[str, Any]:
    if not brief.strip():
        raise HTTPException(status_code=400, detail="Brief cannot be empty.")

    run_id = f"run_{uuid.uuid4().hex[:10]}"
    saved_paths: list[Path] = []

    if len(files) > settings.forgeai_max_files_per_run:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {settings.forgeai_max_files_per_run} files allowed per run.",
        )

    if files:
        up_dir = _upload_dir_for(run_id)
        for uf in files:
            content = await uf.read()
            try:
                safe_name = validate_upload_file(
                    filename=uf.filename or "upload.txt",
                    content=content,
                    content_type=uf.content_type,
                    max_mb=settings.forgeai_max_upload_mb,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            dest = up_dir / safe_name
            dest.write_bytes(content)
            saved_paths.append(dest)

    # Optionally load a bundled synthetic demo dataset if user selected one in the wizard
    if not saved_paths and demo_dataset:
        safe_ds = Path(demo_dataset).name
        ds_dir = settings.demo_data_path / safe_ds
        if ds_dir.is_dir():
            saved_paths = [
                f
                for f in sorted(ds_dir.iterdir())
                if f.is_file() and f.suffix.lower() in {".pdf", ".txt", ".md", ".csv"}
            ]

    if not saved_paths:
        raise HTTPException(
            status_code=400,
            detail="Please upload at least one PDF, TXT, MD, or CSV document (or select a sample dataset).",
        )

    budget_cfg = BudgetConfig(
        max_llm_calls=max(1, min(500, max_llm_calls)),
        max_estimated_tokens=max(1000, min(2000000, max_estimated_tokens)),
        max_iterations=max(0, min(3, max_iterations)),
    )
    ret_cfg = RetrievalConfig(
        method=retrieval_method if retrieval_method in {"hybrid_rrf", "bm25", "semantic_tfidf"} else "hybrid_rrf",
        top_k=max(1, min(20, top_k)),
        bm25_weight=max(0.0, min(1.0, bm25_weight)),
        semantic_weight=round(1.0 - max(0.0, min(1.0, bm25_weight)), 2),
        enable_reranking=enable_reranking,
        enable_query_expansion=enable_query_expansion,
    )

    try:
        run = orchestrator.create_run(
            project_name=project_name,
            brief=brief,
            file_paths=saved_paths,
            mode=mode,
            requested_language=language,
            provider_id=provider_id,
            model_name=model_name,
            budget_config=budget_cfg,
            retrieval_config=ret_cfg,
            run_id=run_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if sync:
        run = orchestrator.execute_run(run.run_id)
    else:
        orchestrator.launch_background(run.run_id)

    return run.model_dump()


@router.get("/runs")
def list_runs() -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []
    for r in run_store.list_runs():
        summaries.append(
            {
                "run_id": r.run_id,
                "project_name": r.project_name,
                "brief": r.brief,
                "mode": r.mode.value,
                "status": r.status.value,
                "current_stage": r.current_stage,
                "execution_mode": r.execution_mode.value,
                "provider_id": r.provider_id,
                "model_name": r.model_name,
                "is_demo_artifact": r.is_demo_artifact,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
                "document_count": r.document_inventory.total_documents if r.document_inventory else len(r.document_paths),
                "initial_score": r.initial_scorecard.overall_score if r.initial_scorecard else None,
                "final_score": r.final_scorecard.overall_score if r.final_scorecard else None,
                "passed_cases": r.final_scorecard.passed_cases if r.final_scorecard else None,
                "total_cases": r.final_scorecard.total_cases if r.final_scorecard else None,
                "iterations_executed": len(r.optimization_history),
                "verdict": r.final_report.verdict if r.final_report else None,
                "has_baseline": r.baseline_comparison is not None,
                "regression_count": len(r.regression_reports),
            }
        )
    return summaries


def _get_run_or_404(run_id: str):
    run = run_store.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return run


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    return _get_run_or_404(run_id).model_dump()


@router.get("/runs/{run_id}/events")
async def stream_run_events(run_id: str):
    run = _get_run_or_404(run_id)

    async def event_generator():
        # Immediately emit current snapshot so reconnecting clients see accurate live state
        yield {
            "event": "snapshot",
            "data": json.dumps(
                {
                    "run_id": run.run_id,
                    "status": run.status.value,
                    "current_stage": run.current_stage,
                    "stages": [s.model_dump() for s in run.stages],
                }
            ),
        }
        if run.status.value in {"completed", "failed", "stopped_budget"}:
            return
        async for ev in orchestrator.events.subscribe(run_id):
            yield {"event": ev["event"], "data": json.dumps(ev)}

    return EventSourceResponse(event_generator())


@router.get("/runs/{run_id}/agent")
def get_run_agent(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    if not run.agent_definition:
        raise HTTPException(status_code=404, detail="Agent definition not yet generated.")
    return run.agent_definition.model_dump()


@router.get("/runs/{run_id}/artifacts")
def get_run_artifacts(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    return {
        "run_id": run.run_id,
        "artifact_references": run.artifact_references,
        "document_inventory": run.document_inventory.model_dump() if run.document_inventory else None,
        "groundability_report": run.groundability_report.model_dump() if run.groundability_report else None,
        "requirements": run.requirements.model_dump() if run.requirements else None,
        "human_checkpoint": run.human_checkpoint.model_dump() if run.human_checkpoint else None,
    }


@router.get("/runs/{run_id}/evaluations")
def get_run_evaluations(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    return {
        "run_id": run.run_id,
        "dataset": run.evaluation_dataset.model_dump() if run.evaluation_dataset else None,
        "initial_scorecard": run.initial_scorecard.model_dump() if run.initial_scorecard else None,
        "final_scorecard": run.final_scorecard.model_dump() if run.final_scorecard else None,
    }


@router.get("/runs/{run_id}/iterations")
def get_run_iterations(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    return {
        "run_id": run.run_id,
        "initial_score": run.initial_scorecard.overall_score if run.initial_scorecard else None,
        "final_score": run.final_scorecard.overall_score if run.final_scorecard else None,
        "iterations": [it.model_dump() for it in run.optimization_history],
    }


@router.get("/runs/{run_id}/trace")
def get_run_trace(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    return {
        "run_id": run.run_id,
        "status": run.status.value,
        "current_stage": run.current_stage,
        "stages": [s.model_dump() for s in run.stages],
        "human_checkpoint": run.human_checkpoint.model_dump() if run.human_checkpoint else None,
    }


@router.get("/runs/{run_id}/report")
def get_run_report(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    return {
        "run_id": run.run_id,
        "final_report": run.final_report.model_dump() if run.final_report else None,
        "security_audit": run.security_audit.model_dump() if run.security_audit else None,
        "budget_report": run.budget_report.model_dump() if run.budget_report else None,
    }


@router.post("/runs/{run_id}/chat")
def chat_with_generated_agent(run_id: str, payload: ChatRequest) -> dict[str, Any]:
    _get_run_or_404(run_id)
    try:
        resp = orchestrator.chat_with_agent(
            run_id=run_id,
            message=payload.message,
            output_language=payload.output_language,
            history=payload.history,
        )
        return resp.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/runs/{run_id}/approve")
def approve_requirements(
    run_id: str,
    payload: ApproveRequirementsRequest,
    sync: bool = False,
) -> dict[str, Any]:
    _get_run_or_404(run_id)
    run = orchestrator.approve_and_resume(run_id=run_id, payload=payload, background=not sync)
    return run.model_dump()


@router.post("/runs/{run_id}/revise")
def revise_requirements(run_id: str, payload: ReviseRequirementsRequest) -> dict[str, Any]:
    _get_run_or_404(run_id)
    run = orchestrator.revise_requirements(run_id=run_id, payload=payload)
    return run.model_dump()


@router.get("/runs/{run_id}/tournament")
def get_prompt_tournament(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    if not run.prompt_tournament:
        raise HTTPException(status_code=404, detail="Prompt tournament results not available yet.")
    return run.prompt_tournament.model_dump()


@router.get("/runs/{run_id}/baseline")
def get_baseline_comparison(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    if not run.baseline_comparison:
        return {"run_id": run_id, "available": False, "comparison": None}
    return {"run_id": run_id, "available": True, "comparison": run.baseline_comparison.model_dump()}


@router.post("/runs/{run_id}/regression")
async def run_document_regression(
    run_id: str,
    files: list[UploadFile] = File(default=[]),
) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    if not run.agent_definition or not run.final_scorecard:
        raise HTTPException(status_code=400, detail="Run must complete before running regression mode.")

    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one updated document for regression analysis.")

    reg_dir = _upload_dir_for(f"{run_id}_reg_{uuid.uuid4().hex[:6]}")
    updated_paths: list[Path] = []
    for uf in files:
        content = await uf.read()
        try:
            safe_name = validate_upload_file(
                filename=uf.filename or "updated.txt",
                content=content,
                content_type=uf.content_type,
                max_mb=settings.forgeai_max_upload_mb,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        dest = reg_dir / safe_name
        dest.write_bytes(content)
        updated_paths.append(dest)

    report = orchestrator.run_regression(
        run_id=run_id,
        updated_file_paths=updated_paths,
        save_to_dir=settings.artifacts_path / "regression",
    )
    return report.model_dump()


@router.get("/runs/{run_id}/budget")
def get_run_budget(run_id: str) -> dict[str, Any]:
    run = _get_run_or_404(run_id)
    if not run.budget_report:
        raise HTTPException(status_code=404, detail="Budget report not available.")
    return run.budget_report.model_dump()


@router.post("/runs/{run_id}/export")
def export_run_bundle(run_id: str) -> JSONResponse:
    run = _get_run_or_404(run_id)
    bundle = {
        "exported_by": "ForgeAI Autonomous Multi-Agent Factory",
        "run_id": run.run_id,
        "project_name": run.project_name,
        "execution_mode": run.execution_mode.value,
        "requirements": run.requirements.model_dump() if run.requirements else None,
        "groundability_report": run.groundability_report.model_dump() if run.groundability_report else None,
        "agent_definition": run.agent_definition.model_dump() if run.agent_definition else None,
        "prompt_tournament": run.prompt_tournament.model_dump() if run.prompt_tournament else None,
        "evaluation_dataset": run.evaluation_dataset.model_dump() if run.evaluation_dataset else None,
        "initial_scorecard": run.initial_scorecard.model_dump() if run.initial_scorecard else None,
        "optimization_history": [it.model_dump() for it in run.optimization_history],
        "final_scorecard": run.final_scorecard.model_dump() if run.final_scorecard else None,
        "security_audit": run.security_audit.model_dump() if run.security_audit else None,
        "budget_report": run.budget_report.model_dump() if run.budget_report else None,
        "baseline_comparison": run.baseline_comparison.model_dump() if run.baseline_comparison else None,
        "regression_reports": [r.model_dump() for r in run.regression_reports],
        "final_report": run.final_report.model_dump() if run.final_report else None,
    }
    return JSONResponse(
        content=bundle,
        headers={"Content-Disposition": f'attachment; filename="forgeai_{run.run_id}_bundle.json"'},
    )
