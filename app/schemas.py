"""Pydantic schemas: tool I/O, risk levels, roles, and the agent task contract."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Role(str, Enum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    OPERATOR = "operator"
    ADMIN = "admin"


# role hierarchy: higher index = more privilege
ROLE_ORDER = [Role.VIEWER, Role.ANALYST, Role.OPERATOR, Role.ADMIN]


class RiskLevel(str, Enum):
    LOW = "low"          # execute immediately
    MEDIUM = "medium"    # confirm
    HIGH = "high"        # human approval required


class TaskStatus(str, Enum):
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    DENIED = "denied"
    REJECTED = "rejected"
    FAILED = "failed"


# ---- tool input schemas (validated before any tool runs) ----
class CalculatorInput(BaseModel):
    expression: str = Field(description="arithmetic expression, e.g. '2 * (3 + 4)'")


class FileSearchInput(BaseModel):
    query: str
    filename: str | None = None


class CsvQueryInput(BaseModel):
    column: str
    op: str = Field(default="sum", description="sum|avg|count|max|min")
    group_by: str | None = None


class WebSearchInput(BaseModel):
    query: str


class CreateTicketInput(BaseModel):
    title: str
    body: str = ""
    priority: str = "normal"


# ---- agent task contract ----
class TaskRequest(BaseModel):
    request: str
    user: str = "alice"
    role: Role = Role.ANALYST


class ApprovalDecision(BaseModel):
    action: str = "approve"          # approve | reject | modify
    modified_args: dict | None = None
    reviewer: str = "human"
    note: str = ""


class ToolCall(BaseModel):
    tool: str
    args: dict
    reasoning: str = ""
    risk: RiskLevel = RiskLevel.LOW
    requires_approval: bool = False


class TaskResult(BaseModel):
    task_id: str
    status: TaskStatus
    answer: str = ""
    tool_call: ToolCall | None = None
    trace: list[dict] = Field(default_factory=list)
