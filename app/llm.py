"""Planner: turn a natural-language request into ONE structured tool call.

The keyless `test` planner is deterministic and intent-aware so the whole graph
runs in CI. Real providers return the same JSON shape.
"""
from __future__ import annotations

import json
import re

from .config import get_settings

PLANNER_SYSTEM = (
    "You are a tool-using agent planner. Given a user request and a list of tools, "
    "choose ONE tool and its arguments. Respond ONLY with JSON: "
    '{"tool": "<name>", "args": {...}, "reasoning": "<why>"}'
)


def _call(system: str, user: str) -> dict:
    s = get_settings()
    if s.llm_provider == "openai":
        from openai import OpenAI
        r = OpenAI().chat.completions.create(
            model=s.planner_model, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}])
        return json.loads(r.choices[0].message.content)
    if s.llm_provider == "anthropic":
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model=s.planner_model, max_tokens=300, system=system,
            messages=[{"role": "user", "content": user + "\nReturn only JSON."}])
        return json.loads(r.content[0].text)
    if s.llm_provider == "ollama":
        import requests
        r = requests.post(f"{s.ollama_host}/api/chat", timeout=120, json={
            "model": s.planner_model, "stream": False, "format": "json",
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}]})
        return json.loads(r.json()["message"]["content"])
    return _test_plan(user)


def _test_plan(user: str) -> dict:
    """Deterministic intent router for the demo/CI.

    Parse ONLY the REQUEST portion — the TOOLS list in the prompt contains tool
    names ('create_ticket', etc.) that would otherwise hijack intent matching.
    """
    user = user.split("REQUEST:", 1)[-1].strip()
    low = user.lower()
    if re.search(r"\d+\s*[-+*/]", low) or "calculate" in low or "compute" in low:
        expr = re.search(r"[-+*/().\d\s]{3,}", user)
        return {"tool": "calculator", "args": {"expression": (expr.group().strip() if expr else "1+1")},
                "reasoning": "request is arithmetic"}
    if "ticket" in low or "create a" in low or "open a" in low:
        return {"tool": "create_ticket",
                "args": {"title": user[:60], "priority": "high" if "urgent" in low else "normal"},
                "reasoning": "request asks to create a ticket (side effect)"}
    if "revenue" in low or "units" in low or "sum" in low or "average" in low or "csv" in low:
        col = "revenue" if "revenue" in low else "units"
        gb = "region" if "region" in low else None
        op = "avg" if "average" in low else "sum"
        return {"tool": "csv_query", "args": {"column": col, "op": op, "group_by": gb},
                "reasoning": "request is a CSV aggregation"}
    if "search the web" in low or "look up" in low or "google" in low:
        return {"tool": "web_search", "args": {"query": user[:80]}, "reasoning": "web lookup"}
    return {"tool": "file_search", "args": {"query": _keyword(user)},
            "reasoning": "default to sandbox file search"}


def _keyword(text: str) -> str:
    stop = {"how", "do", "i", "the", "a", "to", "what", "is", "find", "search",
            "for", "in", "about", "where", "can", "you"}
    words = [w.strip("?.,") for w in text.lower().split() if w not in stop and len(w) > 2]
    return words[0] if words else "runbook"


def plan(request: str) -> dict:
    tool_list = "calculator, file_search, csv_query, web_search, create_ticket"
    return _call(PLANNER_SYSTEM, f"TOOLS: {tool_list}\nREQUEST: {request}")
