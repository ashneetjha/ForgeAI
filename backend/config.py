"""Application configuration powered by pydantic-settings."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    forgeai_env: str = "development"
    forgeai_host: str = "127.0.0.1"
    forgeai_port: int = 8000
    forgeai_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Zero-cost local inference (Ollama)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_default_model: str = "qwen3:8b"
    ollama_embed_model: str = "nomic-embed-text"

    # Optional free-tier OpenAI-compatible remote provider (opt-in only)
    openai_compat_enabled: bool = False
    openai_compat_base_url: str = ""
    openai_compat_api_key: str = ""
    openai_compat_model: str = ""

    forgeai_default_provider: str = "auto"

    # Upload & security limits
    forgeai_max_upload_mb: int = 15
    forgeai_max_files_per_RUN: int = 20
    forgeai_max_files_per_run: int = 20
    forgeai_request_timeout_seconds: int = 90

    # Budget defaults
    forgeai_default_max_llm_calls: int = 45
    forgeai_default_max_tokens: int = 120000
    forgeai_default_max_iterations: int = 3

    # Paths
    forgeai_db_path: str = str(ROOT_DIR / "backend" / "data" / "runtime.db")
    forgeai_artifacts_dir: str = str(ROOT_DIR / "artifacts")
    forgeai_demo_data_dir: str = str(ROOT_DIR / "demo_data")
    forgeai_prompts_dir: str = str(ROOT_DIR / "prompts")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.forgeai_cors_origins.split(",") if o.strip()]

    @property
    def artifacts_path(self) -> Path:
        p = Path(self.forgeai_artifacts_dir)
        return p if p.is_absolute() else ROOT_DIR / p

    @property
    def demo_data_path(self) -> Path:
        p = Path(self.forgeai_demo_data_dir)
        return p if p.is_absolute() else ROOT_DIR / p

    @property
    def prompts_path(self) -> Path:
        p = Path(self.forgeai_prompts_dir)
        return p if p.is_absolute() else ROOT_DIR / p

    @property
    def db_file(self) -> Path:
        p = Path(self.forgeai_db_path)
        return p if p.is_absolute() else ROOT_DIR / p


settings = Settings()
