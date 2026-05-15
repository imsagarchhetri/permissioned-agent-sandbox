"""Agent runner: start a task (may pause for approval) and resume it.

Uses a single compiled graph with an in-process MemorySaver checkpointer, so a
paused task's state survives until a human resumes it. (For multi-process
deployments, swap MemorySaver for a SQLite/Postgres checkpointer.)
"""
from __future__ import annotations

import uuid
from functools import lru_cache

from langgraph.types import Command

from . import db
from .graph import build_graph
from .schemas import (ApprovalDecision, RiskLevel, TaskRequest, TaskResult,
                      TaskStatus, ToolCall)
from .tracing import clear_spans, finished_spans


@lru_cache
def _graph():
    return build_graph()


def _config(task_id: str) -> dict:
    return {"configurable": {"thread_id": task_id}}


def _tool_call(state: dict) -> ToolCall | None:
    if not state.get("tool"):
        return None
    return ToolCall(
        tool=state["tool"], args=state.get("modified_args") or state.get("args", {}),
        reasoning=state.get("reasoning", ""),
        risk=RiskLevel(state.get("risk", "low")),
        requires_approval=bool(state.get("requires_approval")))


def _finish(task_id: str, req: TaskRequest, result: dict, trace: list) -> TaskResult:
    interrupted = bool(result.get("__interrupt__"))
    if interrupted:
        status = TaskStatus.AWAITING_APPROVAL
        answer = ""
    else:
        status = TaskStatus(result.get("status", "completed"))
        answer = result.get("answer", "")
    db.save_task(task_id, req.user, req.role.value, req.request, status.value,
                 tool=result.get("tool", ""), args=result.get("args", {}),
                 answer=answer, trace=trace)
    return TaskResult(task_id=task_id, status=status, answer=answer,
                      tool_call=_tool_call(result), trace=trace)


def run(req: TaskRequest) -> TaskResult:
    db.init_db()
    task_id = uuid.uuid4().hex[:12]
    clear_spans()
    db.save_task(task_id, req.user, req.role.value, req.request,
                 TaskStatus.RUNNING.value)
    state = {"task_id": task_id, "request": req.request, "role": req.role.value,
             "user": req.user}
    result = _graph().invoke(state, _config(task_id))
    return _finish(task_id, req, result, finished_spans())


def resume(task_id: str, decision: ApprovalDecision) -> TaskResult:
    rec = db.get_task(task_id)
    if rec is None:
        raise KeyError(f"unknown task {task_id}")
    clear_spans()
    result = _graph().invoke(Command(resume=decision.model_dump()), _config(task_id))
    # merge prior trace (plan/permission/approval) with resume spans (execute/finalize)
    import json
    prior = json.loads(rec.trace_json or "[]")
    req = TaskRequest(request=rec.request, user=rec.user, role=rec.role)
    return _finish(task_id, req, result, prior + finished_spans())
