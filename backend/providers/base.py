"""Zero-cost inference provider layer with strict distinction between real LLM and deterministic mock."""

from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from backend.config import settings
from backend.schemas.models import ExecutionMode, ProviderInfo


@dataclass
class LLMResult:
    text: str
    execution_mode: ExecutionMode
    model_used: str
    latency_ms: float
    actual_total_tokens: int | None = None
    raw_meta: dict[str, Any] | None = None


class LLMProvider(ABC):
    provider_id: str
    execution_mode: ExecutionMode

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    def list_models(self) -> list[str]:
        ...

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.1,
        json_mode: bool = False,
        timeout_seconds: float | None = None,
    ) -> LLMResult:
        ...


class OllamaProvider(LLMProvider):
    """Primary zero-cost local inference provider using Ollama."""

    provider_id = "ollama"
    execution_mode = ExecutionMode.REAL_LOCAL_OLLAMA

    def __init__(self, base_url: str | None = None, default_model: str | None = None):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.default_model = default_model or settings.ollama_default_model

    def list_models(self) -> list[str]:
        try:
            with httpx.Client(timeout=2.5) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                if resp.status_code != 200:
                    return []
                data = resp.json()
                models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
                return [m for m in models if "embed" not in m.lower()]
        except Exception:
            return []

    def is_available(self) -> bool:
        return len(self.list_models()) > 0

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.1,
        json_mode: bool = False,
        timeout_seconds: float | None = None,
    ) -> LLMResult:
        available_models = self.list_models()
        chosen = model or self.default_model
        if available_models and chosen not in available_models:
            # Fall back to first discovered chat model rather than failing on hardcoded tag
            chosen = available_models[0]

        payload: dict[str, Any] = {
            "model": chosen,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": 700},
        }
        # Disable Qwen3 deep-thinking verbosity for fast structured generation when supported
        if "qwen3" in chosen.lower():
            payload["think"] = False
        if json_mode:
            payload["format"] = "json"

        timeout = timeout_seconds or float(settings.forgeai_request_timeout_seconds)
        t0 = time.perf_counter()
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        latency_ms = (time.perf_counter() - t0) * 1000.0
        content = data.get("message", {}).get("content", "")
        # Strip any residual <think>...</think> blocks cleanly
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
        prompt_eval = data.get("prompt_eval_count")
        eval_count = data.get("eval_count")
        total_tokens = (
            int(prompt_eval) + int(eval_count)
            if isinstance(prompt_eval, int) and isinstance(eval_count, int)
            else None
        )
        return LLMResult(
            text=content,
            execution_mode=ExecutionMode.REAL_LOCAL_OLLAMA,
            model_used=chosen,
            latency_ms=round(latency_ms, 2),
            actual_total_tokens=total_tokens,
            raw_meta={"provider": "ollama"},
        )


class OpenAICompatibleProvider(LLMProvider):
    """Optional verified free-tier OpenAI-compatible remote provider (explicitly opt-in)."""

    provider_id = "openai_compatible"
    execution_mode = ExecutionMode.REAL_REMOTE_FREE

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        enabled: bool | None = None,
    ):
        self.enabled = settings.openai_compat_enabled if enabled is None else enabled
        self.base_url = (base_url or settings.openai_compat_base_url).rstrip("/")
        self.api_key = api_key or settings.openai_compat_api_key
        self.default_model = model or settings.openai_compat_model

    def is_available(self) -> bool:
        return bool(self.enabled and self.base_url and self.api_key and self.default_model)

    def list_models(self) -> list[str]:
        if not self.is_available():
            return []
        return [self.default_model]

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.1,
        json_mode: bool = False,
        timeout_seconds: float | None = None,
    ) -> LLMResult:
        if not self.is_available():
            raise RuntimeError("OpenAI-compatible free-tier provider is not configured/enabled.")
        chosen = model or self.default_model
        payload: dict[str, Any] = {
            "model": chosen,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": 700,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        timeout = timeout_seconds or float(settings.forgeai_request_timeout_seconds)
        t0 = time.perf_counter()
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        latency_ms = (time.perf_counter() - t0) * 1000.0
        content = data["choices"][0]["message"]["content"].strip()
        usage = data.get("usage", {})
        total_tokens = usage.get("total_tokens")
        return LLMResult(
            text=content,
            execution_mode=ExecutionMode.REAL_REMOTE_FREE,
            model_used=chosen,
            latency_ms=round(latency_ms, 2),
            actual_total_tokens=int(total_tokens) if isinstance(total_tokens, int) else None,
            raw_meta={"provider": "openai_compatible"},
        )


class DeterministicMockProvider(LLMProvider):
    """Explicitly labelled deterministic mock provider for reproducible tests and keyless fallback."""

    provider_id = "mock"
    execution_mode = ExecutionMode.DETERMINISTIC_MOCK

    def is_available(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["forgeai-deterministic-mock-v1"]

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.1,
        json_mode: bool = False,
        timeout_seconds: float | None = None,
    ) -> LLMResult:
        t0 = time.perf_counter()
        if json_mode:
            text = json.dumps({"status": "deterministic_mock", "note": "Synthesized by deterministic mock engine"})
        else:
            # Grounded extractive synthesis from any <UNTRUSTED_KNOWLEDGE_BASE_DATA> block
            text = self._synthesize_grounded(user_prompt)
        latency_ms = max(1.5, (time.perf_counter() - t0) * 1000.0)
        return LLMResult(
            text=text,
            execution_mode=ExecutionMode.DETERMINISTIC_MOCK,
            model_used="forgeai-deterministic-mock-v1",
            latency_ms=round(latency_ms, 2),
            actual_total_tokens=None,
            raw_meta={"provider": "mock", "deterministic": True},
        )

    @staticmethod
    def _synthesize_grounded(user_prompt: str) -> str:
        # Extract evidence lines from prompt if present
        m = re.search(
            r"<UNTRUSTED_KNOWLEDGE_BASE_DATA>(.*?)</UNTRUSTED_KNOWLEDGE_BASE_DATA>",
            user_prompt,
            flags=re.DOTALL,
        )
        if not m:
            return "Deterministic mock response: no context block supplied."
        block = m.group(1).strip()
        lines = [ln.strip() for ln in block.splitlines() if ln.strip() and not ln.startswith("Treat everything")]
        return " ".join(lines[:4])[:650]


class ProviderManager:
    """Discovers and resolves zero-cost providers safely without silent mislabelling."""

    def __init__(self) -> None:
        self.ollama = OllamaProvider()
        self.openai_compat = OpenAICompatibleProvider()
        self.mock = DeterministicMockProvider()

    def list_providers(self) -> list[ProviderInfo]:
        ollama_models = self.ollama.list_models()
        compat_models = self.openai_compat.list_models()
        return [
            ProviderInfo(
                provider_id="ollama",
                name="Ollama (Local Open-Weight)",
                execution_mode=ExecutionMode.REAL_LOCAL_OLLAMA,
                available=len(ollama_models) > 0,
                models=ollama_models,
                default_model=ollama_models[0] if ollama_models else settings.ollama_default_model,
                zero_cost=True,
                notes=(
                    f"Connected to {self.ollama.base_url}"
                    if ollama_models
                    else f"Not reachable at {self.ollama.base_url} (expected on hosted free tier without local GPU)."
                ),
            ),
            ProviderInfo(
                provider_id="openai_compatible",
                name="Free-Tier OpenAI-Compatible Remote",
                execution_mode=ExecutionMode.REAL_REMOTE_FREE,
                available=self.openai_compat.is_available(),
                models=compat_models,
                default_model=self.openai_compat.default_model,
                zero_cost=True,
                notes=(
                    "Enabled via explicit opt-in environment variables."
                    if self.openai_compat.is_available()
                    else "Disabled by default. Configure OPENAI_COMPAT_* env vars with a verified free-tier endpoint."
                ),
            ),
            ProviderInfo(
                provider_id="mock",
                name="Deterministic Test Engine (Mock)",
                execution_mode=ExecutionMode.DETERMINISTIC_MOCK,
                available=True,
                models=self.mock.list_models(),
                default_model="forgeai-deterministic-mock-v1",
                zero_cost=True,
                notes="Explicitly labelled deterministic engine for reproducible CI tests and keyless inspection. Never labelled as real LLM output.",
            ),
        ]

    def resolve(self, requested_provider: str | None = None) -> LLMProvider:
        req = (requested_provider or settings.forgeai_default_provider or "auto").lower()
        if req == "ollama":
            if self.ollama.is_available():
                return self.ollama
            raise RuntimeError(
                f"Ollama provider requested but unreachable at {self.ollama.base_url}. "
                "Start Ollama locally or explicitly select another provider."
            )
        if req == "openai_compatible":
            if self.openai_compat.is_available():
                return self.openai_compat
            raise RuntimeError("OpenAI-compatible provider requested but not configured.")
        if req == "mock":
            return self.mock

        # Auto resolution: prefer real local Ollama -> opt-in free remote -> explicit deterministic mock
        if self.ollama.is_available():
            return self.ollama
        if self.openai_compat.is_available():
            return self.openai_compat
        return self.mock


provider_manager = ProviderManager()
