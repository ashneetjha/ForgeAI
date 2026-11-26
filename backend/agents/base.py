"""Shared utilities for ForgeAI agents (prompt loading, safe JSON parsing, telemetry)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.config import settings


def load_prompt(relative_path: str) -> str:
    """Load a committed prompt template from prompts/."""
    path: Path = settings.prompts_path / relative_path
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return f"ForgeAI specialized agent ({relative_path})."


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Safely extract the first JSON object from an LLM response without failing on fences."""
    if not text:
        return None
    cleaned = text.strip()
    # Strip markdown code fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return None
    return None
