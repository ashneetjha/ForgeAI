"""Per-run budget enforcement and early-stopping controller (S2)."""

from __future__ import annotations

import time
from backend.schemas.models import BudgetConfig, BudgetEvent, BudgetReport, ExecutionMode


class BudgetTracker:
    """Tracks LLM calls, estimated/actual tokens, latency, iterations, and early-stop rules."""

    def __init__(self, config: BudgetConfig | None = None, execution_mode: ExecutionMode = ExecutionMode.DETERMINISTIC_MOCK):
        self.config = config or BudgetConfig()
        self.execution_mode = execution_mode
        self._start_time = time.monotonic()
        self.llm_calls_used = 0
        self.estimated_input_tokens = 0
        self.estimated_output_tokens = 0
        self.actual_tokens_reported: int | None = None
        self.total_model_latency_ms = 0.0
        self.optimization_iterations_used = 0
        self.early_stopped = False
        self.stop_reason: str | None = None
        self.events: list[BudgetEvent] = []

    @staticmethod
    def estimate_tokens(text: str) -> int:
        if not text:
            return 0
        # Roughly 1 token per 3.6 chars (accounts for English + Devanagari UTF-8 density)
        return max(1, int(len(text) / 3.6))

    def record_llm_call(
        self,
        stage: str,
        prompt_text: str,
        response_text: str,
        latency_ms: float,
        actual_total_tokens: int | None = None,
        note: str = "",
    ) -> None:
        in_tok = self.estimate_tokens(prompt_text)
        out_tok = self.estimate_tokens(response_text)
        self.llm_calls_used += 1
        self.estimated_input_tokens += in_tok
        self.estimated_output_tokens += out_tok
        self.total_model_latency_ms += latency_ms
        if actual_total_tokens is not None:
            self.actual_tokens_reported = (self.actual_tokens_reported or 0) + actual_total_tokens
        self.events.append(
            BudgetEvent(
                stage=stage,
                action="llm_call",
                llm_calls_delta=1,
                input_tokens_delta=in_tok,
                output_tokens_delta=out_tok,
                latency_ms=round(latency_ms, 2),
                note=note,
            )
        )

    def record_iteration(self, iteration: int, note: str = "") -> None:
        self.optimization_iterations_used = max(self.optimization_iterations_used, iteration)
        self.events.append(
            BudgetEvent(stage="OPTIMIZER", action=f"iteration_{iteration}", note=note)
        )

    @property
    def total_estimated_tokens(self) -> int:
        return self.estimated_input_tokens + self.estimated_output_tokens

    @property
    def elapsed_seconds(self) -> float:
        return round(time.monotonic() - self._start_time, 3)

    def check_budget_exhausted(self) -> tuple[bool, str | None]:
        if self.llm_calls_used >= self.config.max_llm_calls:
            return True, f"LLM call budget reached ({self.llm_calls_used}/{self.config.max_llm_calls})"
        if self.total_estimated_tokens >= self.config.max_estimated_tokens:
            return True, (
                f"Estimated token budget reached ({self.total_estimated_tokens}/{self.config.max_estimated_tokens})"
            )
        if self.elapsed_seconds >= self.config.max_runtime_seconds:
            return True, (
                f"Runtime budget reached ({self.elapsed_seconds:.1f}s/{self.config.max_runtime_seconds}s)"
            )
        return False, None

    def should_stop_optimization(
        self,
        next_iteration: int,
        current_score: float,
        last_delta: float | None = None,
    ) -> tuple[bool, str | None]:
        if next_iteration > min(self.config.max_iterations, 3):
            return True, f"Maximum optimization iteration cap reached ({min(self.config.max_iterations, 3)})"
        if current_score >= self.config.target_overall_score:
            return True, f"Target quality threshold met ({current_score:.3f} >= {self.config.target_overall_score:.3f})"
        exhausted, reason = self.check_budget_exhausted()
        if exhausted:
            self.mark_early_stop(reason or "Budget exhausted")
            return True, reason
        if last_delta is not None:
            if last_delta < 0:
                reason = f"Optimization regressed score by {last_delta:.3f}; stopping early."
                self.mark_early_stop(reason)
                return True, reason
            if last_delta < self.config.min_improvement_delta:
                reason = (
                    f"Evaluation improvement plateaued (delta {last_delta:.3f} < {self.config.min_improvement_delta:.3f})."
                )
                self.mark_early_stop(reason)
                return True, reason
        return False, None

    def mark_early_stop(self, reason: str) -> None:
        self.early_stopped = True
        self.stop_reason = reason
        self.events.append(BudgetEvent(stage="BUDGET", action="early_stop", note=reason))

    def to_report(self) -> BudgetReport:
        if self.execution_mode == ExecutionMode.REAL_LOCAL_OLLAMA:
            cost_label = "Estimated $0.00 (local Ollama inference; token counts are estimates unless reported)"
        elif self.execution_mode == ExecutionMode.REAL_REMOTE_FREE:
            cost_label = "Estimated $0.00 (verified free-tier remote endpoint; non-billing estimate)"
        else:
            cost_label = "Estimated $0.00 (deterministic mock engine — zero inference cost)"

        return BudgetReport(
            config=self.config,
            llm_calls_used=self.llm_calls_used,
            estimated_input_tokens=self.estimated_input_tokens,
            estimated_output_tokens=self.estimated_output_tokens,
            actual_tokens_reported=self.actual_tokens_reported,
            tokens_are_estimates=(self.actual_tokens_reported is None),
            total_model_latency_ms=round(self.total_model_latency_ms, 2),
            total_execution_seconds=self.elapsed_seconds,
            optimization_iterations_used=self.optimization_iterations_used,
            estimated_api_cost_usd=0.0,
            cost_label=cost_label,
            early_stopped=self.early_stopped,
            stop_reason=self.stop_reason,
            events=self.events,
        )
