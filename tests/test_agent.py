from app.agent import run, resume
from app.schemas import ApprovalDecision, Role, TaskRequest, TaskStatus


def test_low_risk_calculator_runs_to_completion():
    r = run(TaskRequest(request="calculate 2 * (3 + 4)", role=Role.ANALYST))
    assert r.status == TaskStatus.COMPLETED
    assert r.answer == "14"
    assert r.tool_call.tool == "calculator"


def test_csv_query_completes():
    r = run(TaskRequest(request="what is total revenue by region", role=Role.ANALYST))
    assert r.status == TaskStatus.COMPLETED
    assert "EU" in r.answer and "US" in r.answer


def test_permission_denied_for_role():
    # viewer is not allowed to use csv_query
    r = run(TaskRequest(request="sum the units column", role=Role.VIEWER))
    assert r.status == TaskStatus.DENIED
    assert "may not use" in r.answer


def test_high_risk_tool_pauses_for_approval_then_completes():
    r = run(TaskRequest(request="create a ticket for the outage", role=Role.OPERATOR))
    assert r.status == TaskStatus.AWAITING_APPROVAL
    assert r.tool_call.tool == "create_ticket"
    assert r.tool_call.requires_approval

    done = resume(r.task_id, ApprovalDecision(action="approve"))
    assert done.status == TaskStatus.COMPLETED
    assert "created ticket" in done.answer


def test_high_risk_tool_rejected():
    r = run(TaskRequest(request="create a ticket please", role=Role.OPERATOR))
    assert r.status == TaskStatus.AWAITING_APPROVAL
    done = resume(r.task_id, ApprovalDecision(action="reject"))
    assert done.status == TaskStatus.DENIED


def test_modify_args_on_approval():
    r = run(TaskRequest(request="create a ticket", role=Role.ADMIN))
    done = resume(r.task_id, ApprovalDecision(
        action="modify", modified_args={"title": "Edited title", "priority": "high"}))
    assert done.status == TaskStatus.COMPLETED
    assert "created ticket" in done.answer


def test_trace_has_spans():
    r = run(TaskRequest(request="calculate 10 / 2", role=Role.ANALYST))
    names = {s["name"] for s in r.trace}
    assert {"plan", "permission_check", "execute_tool", "finalize"} <= names
