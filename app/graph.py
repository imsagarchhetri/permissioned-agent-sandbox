"""The agent as an explicit LangGraph state machine.

Nodes: plan -> permission_check -> (approval) -> execute -> finalize, with a
denial branch. High-risk tools pause at `approval` via LangGraph's `interrupt`;
the task resumes after a human decision (Command(resume=...)). A MemorySaver
checkpointer persists graph state across the pause.

Every node is wrapped in an OpenTelemetry span and writes an audit event.
"""
from __future__ import annotations

from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, END, StateGraph
from langgraph.types import interrupt

from . import db
from .llm import plan
from .permissions import (PermissionError, check_rate_limit, check_role,
                          validate_args)
from .registry import get_tool
from .schemas import RiskLevel, Role
from .tracing import span


class AgentState(TypedDict, total=False):
    task_id: str
    request: str
    role: str
    user: str
    tool: str
    args: dict
    reasoning: str
    risk: str
    requires_approval: bool
    permission_error: str | None
    approval_action: str
    modified_args: dict | None
    observation: str
    answer: str
    status: str


# ---------------- nodes ----------------
def plan_node(state: AgentState) -> dict:
    with span("plan", task_id=state["task_id"]):
        p = plan(state["request"])
        db.audit(state["task_id"], "plan", f"{p['tool']} {p.get('args')}")
        return {"tool": p["tool"], "args": p.get("args", {}),
                "reasoning": p.get("reasoning", "")}


def permission_node(state: AgentState) -> dict:
    with span("permission_check", task_id=state["task_id"], tool=state["tool"]):
        tool = get_tool(state["tool"])
        if tool is None:
            db.audit(state["task_id"], "permission_denied", "unknown tool")
            return {"permission_error": f"unknown tool '{state['tool']}'"}
        try:
            check_role(tool, Role(state["role"]))
            validate_args(tool, state["args"])           # raw model args validated
            check_rate_limit(tool, state["user"])
        except PermissionError as e:
            db.audit(state["task_id"], "permission_denied", str(e))
            return {"permission_error": str(e)}
        db.audit(state["task_id"], "permission_ok",
                 f"risk={tool.risk.value} approval={tool.requires_approval}")
        return {"permission_error": None, "risk": tool.risk.value,
                "requires_approval": tool.requires_approval}


def approval_node(state: AgentState) -> dict:
    # Pauses the graph; resumes with the human decision dict.
    db.audit(state["task_id"], "awaiting_approval", state["tool"])
    decision: dict[str, Any] = interrupt({
        "type": "approval_required", "task_id": state["task_id"],
        "tool": state["tool"], "args": state["args"], "risk": state.get("risk"),
        "reasoning": state.get("reasoning", ""),
    })
    db.audit(state["task_id"], "approval_decision", str(decision))
    return {"approval_action": decision.get("action", "reject"),
            "modified_args": decision.get("modified_args")}


def execute_node(state: AgentState) -> dict:
    with span("execute_tool", task_id=state["task_id"], tool=state["tool"]):
        tool = get_tool(state["tool"])
        args = state.get("modified_args") or state["args"]
        validated = validate_args(tool, args)
        try:
            result = tool.run(validated)
        except Exception as e:               # tool failure → safe message
            db.audit(state["task_id"], "tool_error", str(e))
            return {"observation": f"tool error: {e}", "status": "failed"}
        db.audit(state["task_id"], "tool_result", result[:200])
        return {"observation": result}


def finalize_node(state: AgentState) -> dict:
    with span("finalize", task_id=state["task_id"]):
        ans = state.get("observation", "")
        return {"answer": ans, "status": state.get("status", "completed")}


def denied_node(state: AgentState) -> dict:
    with span("denied", task_id=state["task_id"]):
        reason = state.get("permission_error") or "action rejected by reviewer"
        return {"answer": f"Request not completed: {reason}", "status": "denied"}


# ---------------- routing ----------------
def after_permission(state: AgentState) -> str:
    if state.get("permission_error"):
        return "denied"
    if state.get("requires_approval"):
        return "approval"
    return "execute"


def after_approval(state: AgentState) -> str:
    return "execute" if state.get("approval_action") in ("approve", "modify") else "denied"


# ---------------- build ----------------
def build_graph():
    g = StateGraph(AgentState)
    g.add_node("plan", plan_node)
    g.add_node("permission", permission_node)
    g.add_node("approval", approval_node)
    g.add_node("execute", execute_node)
    g.add_node("finalize", finalize_node)
    g.add_node("denied", denied_node)

    g.add_edge(START, "plan")
    g.add_edge("plan", "permission")
    g.add_conditional_edges("permission", after_permission,
                            {"denied": "denied", "approval": "approval", "execute": "execute"})
    g.add_conditional_edges("approval", after_approval,
                            {"execute": "execute", "denied": "denied"})
    g.add_edge("execute", "finalize")
    g.add_edge("finalize", END)
    g.add_edge("denied", END)
    return g.compile(checkpointer=MemorySaver())
