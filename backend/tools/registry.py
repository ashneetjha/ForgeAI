"""Four strictly allowlisted, schema-validated tools (no eval, no arbitrary code execution)."""

from __future__ import annotations

import ast
import csv
import operator
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field

from backend.schemas.models import ToolInvocation

ALLOWED_TOOL_NAMES = {"csv_lookup", "calculator", "datetime_tool", "weather_open_meteo"}

# Safe AST operator table for calculator
_BIN_OPS: dict[type[ast.AST], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.AST], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 20:
            raise ValueError("Exponent exceeds safe limit (|exp| <= 20).")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("Division by zero.")
        return float(_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_ast_node(node.operand)))
    raise ValueError(f"Unsupported or unsafe expression element: {type(node).__name__}")


def safe_calculate(expression: str) -> float:
    """Safely evaluate arithmetic expressions using Python AST (never eval())."""
    expr = expression.strip()
    if not expr or len(expr) > 120:
        raise ValueError("Expression must be 1–120 characters.")
    if any(bad in expr for bad in ["__", "import", "exec", "eval", "lambda", "open", ";"]):
        raise ValueError("Disallowed token in calculator expression.")
    tree = ast.parse(expr, mode="eval")
    return round(_eval_ast_node(tree), 6)


class CSVLookupInput(BaseModel):
    filename: str | None = None
    column: str | None = None
    query: str | None = None
    max_rows: int = Field(default=10, ge=1, le=50)


class CalculatorInput(BaseModel):
    expression: str = Field(..., min_length=1, max_length=120)


class DateTimeInput(BaseModel):
    timezone_name: str = Field(default="UTC", max_length=64)


class WeatherInput(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class ToolRegistry:
    """Executes only tools explicitly attached to an AgentDefinition and present in ALLOWED_TOOL_NAMES."""

    def __init__(self, csv_files: list[Path | str] | None = None):
        self.csv_map: dict[str, Path] = {}
        for p in csv_files or []:
            path = Path(p)
            if path.exists() and path.suffix.lower() == ".csv":
                self.csv_map[path.name] = path

    @staticmethod
    def catalog() -> list[dict[str, Any]]:
        return [
            {
                "name": "csv_lookup",
                "description": "Safe column-validated lookup and filtering over uploaded CSV catalogues.",
                "parameters": CSVLookupInput.model_json_schema(),
                "zero_cost": True,
                "network_required": False,
            },
            {
                "name": "calculator",
                "description": "Safe AST arithmetic calculator (no eval/exec) for totals, discounts, and pro-rata math.",
                "parameters": CalculatorInput.model_json_schema(),
                "zero_cost": True,
                "network_required": False,
            },
            {
                "name": "datetime_tool",
                "description": "Timezone-aware current date and time lookup (e.g., UTC, Asia/Kolkata).",
                "parameters": DateTimeInput.model_json_schema(),
                "zero_cost": True,
                "network_required": False,
            },
            {
                "name": "weather_open_meteo",
                "description": "Opt-in current weather lookup via free Open-Meteo API (attached only when requested).",
                "parameters": WeatherInput.model_json_schema(),
                "zero_cost": True,
                "network_required": True,
            },
        ]

    def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        allowed_tools: list[str],
    ) -> ToolInvocation:
        t0 = time.perf_counter()
        if tool_name not in ALLOWED_TOOL_NAMES:
            return ToolInvocation(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                error=f"Tool '{tool_name}' is not in the global allowlist.",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        if tool_name not in allowed_tools:
            return ToolInvocation(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                error=f"Tool '{tool_name}' is not authorized for this agent.",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        try:
            if tool_name == "calculator":
                params = CalculatorInput(**arguments)
                val = safe_calculate(params.expression)
                result: Any = {"expression": params.expression, "result": val}
            elif tool_name == "csv_lookup":
                params = CSVLookupInput(**arguments)
                result = self._run_csv_lookup(params)
            elif tool_name == "datetime_tool":
                params = DateTimeInput(**arguments)
                result = self._run_datetime(params)
            elif tool_name == "weather_open_meteo":
                params = WeatherInput(**arguments)
                result = self._run_weather(params)
            else:
                raise ValueError(f"Unknown tool: {tool_name}")

            return ToolInvocation(
                tool_name=tool_name,
                arguments=arguments,
                result=result,
                success=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        except Exception as exc:
            return ToolInvocation(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                error=str(exc),
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

    def _run_csv_lookup(self, params: CSVLookupInput) -> dict[str, Any]:
        if not self.csv_map:
            return {"matches": [], "message": "No CSV files registered for this agent."}
        target_path: Path | None = None
        if params.filename and params.filename in self.csv_map:
            target_path = self.csv_map[params.filename]
        else:
            target_path = next(iter(self.csv_map.values()))

        with target_path.open("r", encoding="utf-8", errors="replace") as fh:
            reader = csv.DictReader(fh)
            headers = list(reader.fieldnames or [])
            if params.column and params.column not in headers:
                raise ValueError(
                    f"Invalid column '{params.column}'. Available columns: {', '.join(headers)}"
                )
            rows = list(reader)

        query_lower = (params.query or "").strip().lower()
        matches: list[dict[str, Any]] = []
        for row in rows:
            # Guard CSV formula injection when returning values
            safe_row = {
                k: (v.lstrip("=+-@") if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) and not self._is_numeric(v) else v)
                for k, v in row.items()
                if k is not None
            }
            if not query_lower:
                matches.append(safe_row)
            elif params.column:
                if query_lower in str(safe_row.get(params.column, "")).lower():
                    matches.append(safe_row)
            else:
                row_blob = " ".join(str(v) for v in safe_row.values()).lower()
                tokens = [t for t in query_lower.split() if len(t) > 1]
                if any(t in row_blob for t in tokens) or query_lower in row_blob:
                    matches.append(safe_row)
            if len(matches) >= params.max_rows:
                break

        return {
            "filename": target_path.name,
            "columns": headers,
            "total_rows": len(rows),
            "matched_count": len(matches),
            "matches": matches,
        }

    @staticmethod
    def _is_numeric(val: str) -> bool:
        try:
            float(val)
            return True
        except ValueError:
            return False

    @staticmethod
    def _run_datetime(params: DateTimeInput) -> dict[str, Any]:
        tz = ZoneInfo(params.timezone_name)
        now = datetime.now(timezone.utc).astimezone(tz)
        return {
            "timezone": params.timezone_name,
            "iso": now.isoformat(),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S %Z"),
        }

    @staticmethod
    def _run_weather(params: WeatherInput) -> dict[str, Any]:
        url = "https://api.open-meteo.com/v1/forecast"
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(
                url,
                params={
                    "latitude": params.latitude,
                    "longitude": params.longitude,
                    "current": "temperature_2m,wind_speed_10m,weather_code",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        return {
            "latitude": params.latitude,
            "longitude": params.longitude,
            "current": data.get("current", {}),
            "units": data.get("current_units", {}),
            "source": "Open-Meteo Free API",
        }
