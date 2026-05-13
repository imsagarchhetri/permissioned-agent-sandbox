"""Tool registry: binds each tool to its input schema + permission metadata.

Every tool declares: input schema, allowed roles, risk level, whether approval is
required, and a rate limit. This is the single source of truth the permission
layer consults.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Type

from pydantic import BaseModel

from . import tools
from .schemas import (CalculatorInput, CreateTicketInput, CsvQueryInput,
                      FileSearchInput, RiskLevel, Role, WebSearchInput)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: Type[BaseModel]
    run: Callable[[BaseModel], str]
    allowed_roles: tuple[Role, ...]
    risk: RiskLevel
    requires_approval: bool
    rate_limit_per_min: int = 10


REGISTRY: dict[str, Tool] = {
    "calculator": Tool(
        "calculator", "Evaluate an arithmetic expression.",
        CalculatorInput, tools.run_calculator,
        allowed_roles=(Role.VIEWER, Role.ANALYST, Role.OPERATOR, Role.ADMIN),
        risk=RiskLevel.LOW, requires_approval=False),
    "file_search": Tool(
        "file_search", "Search files inside the sandbox folder.",
        FileSearchInput, tools.run_file_search,
        allowed_roles=(Role.VIEWER, Role.ANALYST, Role.OPERATOR, Role.ADMIN),
        risk=RiskLevel.LOW, requires_approval=False),
    "csv_query": Tool(
        "csv_query", "Aggregate a column of the sales CSV.",
        CsvQueryInput, tools.run_csv_query,
        allowed_roles=(Role.ANALYST, Role.OPERATOR, Role.ADMIN),
        risk=RiskLevel.LOW, requires_approval=False),
    "web_search": Tool(
        "web_search", "Search the web (mock).",
        WebSearchInput, tools.run_web_search,
        allowed_roles=(Role.ANALYST, Role.OPERATOR, Role.ADMIN),
        risk=RiskLevel.MEDIUM, requires_approval=False),
    "create_ticket": Tool(
        "create_ticket", "Create a support ticket (side effect).",
        CreateTicketInput, tools.run_create_ticket,
        allowed_roles=(Role.OPERATOR, Role.ADMIN),
        risk=RiskLevel.HIGH, requires_approval=True),
}


def get_tool(name: str) -> Tool | None:
    return REGISTRY.get(name)
