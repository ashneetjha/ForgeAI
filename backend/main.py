"""FastAPI application entrypoint for ForgeAI."""

from __future__ import annotations


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router as api_router
from backend.config import ROOT_DIR, settings

app = FastAPI(
    title="ForgeAI — Autonomous Multi-Agent Factory",
    description=(
        "Autonomous 10-agent GenAI engineering platform that builds, evaluates, optimizes, "
        "audits, and runs bilingual (English + Hindi) RAG & tool-augmented AI agents."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list + ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

# Optional single-service fallback: serve compiled React SPA if frontend/dist is present
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.is_dir() and (FRONTEND_DIST / "index.html").is_file():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
else:

    @app.get("/")
    def root_info() -> dict[str, str]:
        return {
            "service": "ForgeAI Backend API",
            "docs": "/docs",
            "health": "/api/health",
        }
