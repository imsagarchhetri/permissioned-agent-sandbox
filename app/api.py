"""FastAPI: submit tasks, manage approvals, inspect traces.

    uvicorn app.api:app --reload
"""
from __future__ import annotations

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from . import __version__, db
from .agent import resume, run
from .schemas import ApprovalDecision, TaskRequest, TaskResult


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Permissioned Agent Sandbox", version=__version__, lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.post("/v1/tasks", response_model=TaskResult)
def submit_task(req: TaskRequest):
    return run(req)


@app.post("/v1/tasks/{task_id}/decision", response_model=TaskResult)
def decide(task_id: str, decision: ApprovalDecision):
    try:
        return resume(task_id, decision)
    except KeyError:
        raise HTTPException(404, "unknown task")


@app.get("/v1/approvals")
def pending_approvals():
    rows = db.tasks_by_status("awaiting_approval")
    return [{"task_id": r.id, "user": r.user, "role": r.role, "request": r.request,
             "tool": r.tool, "args": json.loads(r.args_json)} for r in rows]


@app.get("/v1/tasks/{task_id}")
def get_task(task_id: str):
    r = db.get_task(task_id)
    if r is None:
        raise HTTPException(404, "unknown task")
    return {"task_id": r.id, "status": r.status, "request": r.request,
            "tool": r.tool, "args": json.loads(r.args_json), "answer": r.answer,
            "trace": json.loads(r.trace_json)}
