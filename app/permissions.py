"""Deterministic permission + rate-limit checks. The model proposes; this
module disposes — raw model text never becomes an action without passing here.
"""
from __future__ import annotations

import time
from collections import defaultdict

from pydantic import ValidationError

from .config import get_settings
from .registry import Tool
from .schemas import Role

# in-memory sliding-window counters (swap for Redis in prod)
_calls: dict[tuple[str, str], list[float]] = defaultdict(list)


class PermissionError(Exception):
    pass


def check_role(tool: Tool, role: Role) -> None:
    if role not in tool.allowed_roles:
        raise PermissionError(
            f"role '{role.value}' may not use tool '{tool.name}'")


def check_rate_limit(tool: Tool, user: str) -> None:
    now = time.time()
    key = (user, tool.name)
    window = [t for t in _calls[key] if now - t < 60]
    if len(window) >= tool.rate_limit_per_min:
        raise PermissionError(f"rate limit exceeded for '{tool.name}'")
    window.append(now)
    _calls[key] = window


def validate_args(tool: Tool, args: dict):
    """Validate raw model args against the tool's Pydantic schema."""
    try:
        return tool.input_model(**args)
    except ValidationError as e:
        raise PermissionError(f"invalid args for '{tool.name}': {e.errors()[0]['msg']}")


def reset_rate_limits():
    _calls.clear()
