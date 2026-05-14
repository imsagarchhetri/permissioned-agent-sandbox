"""Mock web search (deterministic stub — no network)."""
from __future__ import annotations

from ..schemas import WebSearchInput


def run_web_search(inp: WebSearchInput) -> str:
    return (f"[mock results for '{inp.query}']\n"
            f"1. Overview of {inp.query}\n2. Best practices for {inp.query}\n"
            f"3. Common pitfalls with {inp.query}")
