#!/usr/bin/env python3
"""Standalone CLI runner for any ForgeAI-generated agent_definition.json (Requirement M8)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.agents.runtime import RuntimeAgent  # noqa: E402
from backend.providers.base import provider_manager  # noqa: E402
from backend.schemas.models import LanguageCode  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ForgeAI Standalone Generated Agent Runtime (independent of factory)."
    )
    parser.add_argument("--agent", required=True, help="Path to exported agent_definition.json")
    parser.add_argument("--docs", required=True, help="Folder containing PDF/TXT/MD/CSV knowledge base files")
    parser.add_argument("--query", help="Single-shot query (omit for interactive REPL)")
    parser.add_argument("--provider", default="auto", choices=["auto", "ollama", "openai_compatible", "mock"])
    parser.add_argument("--lang", choices=["en", "hi", "code_mixed"], default=None)
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")
    args = parser.parse_args()

    docs_dir = Path(args.docs)
    if not docs_dir.exists():
        print(f"Error: docs path '{docs_dir}' does not exist.", file=sys.stderr)
        return 1

    doc_files = (
        [docs_dir]
        if docs_dir.is_file()
        else [
            p
            for p in sorted(docs_dir.iterdir())
            if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".md", ".csv"}
        ]
    )
    provider = provider_manager.resolve(args.provider)
    runtime = RuntimeAgent.from_files(args.agent, doc_files, provider=provider)
    out_lang = LanguageCode(args.lang) if args.lang else None

    if args.query:
        resp = runtime.answer(args.query, output_language=out_lang)
        if args.json:
            print(resp.model_dump_json(indent=2))
        else:
            print(f"\n[{runtime.definition.name} | mode={resp.execution_mode.value} | lang={resp.response_language.value}]")
            print(resp.answer)
            if resp.citations:
                print("\nVerified Citations:")
                for c in resp.citations:
                    print(f"  - {c.filename} (p.{c.page_number or 1}, chunk={c.chunk_id})")
            if resp.tool_invocations:
                print("\nTools Used:")
                for t in resp.tool_invocations:
                    print(f"  - {t.tool_name}: {json.dumps(t.result)}")
        return 0

    print(f"ForgeAI Standalone Runtime — {runtime.definition.name} (v{runtime.definition.version})")
    print(f"Provider: {provider.provider_id} ({provider.execution_mode.value}) | Documents: {len(doc_files)}")
    print("Type your question in English, Hindi (हिन्दी), or Hinglish. Type 'exit' to quit.\n")
    history: list[dict[str, str]] = []
    while True:
        try:
            q = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q or q.lower() in {"exit", "quit"}:
            break
        resp = runtime.answer(q, output_language=out_lang, history=history)
        print(f"\nAgent > {resp.answer}\n")
        history.append({"role": "user", "content": q})
        history.append({"role": "assistant", "content": resp.answer})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
