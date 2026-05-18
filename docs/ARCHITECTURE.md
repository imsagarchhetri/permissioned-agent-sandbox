# Architecture & Flow

## The LangGraph state machine

```
            ┌─────────────────────── compiled graph (MemorySaver checkpointer) ───────────────────────┐
 START ─► plan ─► permission ──after_permission──► execute ─► finalize ─► END
                     │                              ▲   ▲
                     │  permission_error            │   │ approve / modify
                     ├──────────────► denied ◄──────┘   │
                     │                          reject  │
                     └── requires_approval ─► approval ─┘  (interrupt — pauses here)
            └────────────────────────────────────────────────────────────────────────────────────────┘

 Every node:  OpenTelemetry span  +  audit event (DB)
```

### Nodes (`app/graph.py`)
| Node | Does |
|---|---|
| `plan` | LLM picks ONE tool + args + reasoning |
| `permission` | role check + Pydantic arg validation + rate limit; sets risk/approval |
| `approval` | `interrupt(...)` — **pauses** the graph for a human decision |
| `execute` | validate args again, run the tool, capture observation |
| `finalize` | produce the answer |
| `denied` | safe explanation (no permission, or rejected) |

### Routing
- `after_permission`: `permission_error` → **denied**; `requires_approval` →
  **approval**; else → **execute**.
- `after_approval`: action `approve`/`modify` → **execute**; else → **denied**.

## Human-in-the-loop pause/resume

1. `agent.run(request)` invokes the graph with `thread_id = task_id`.
2. If a high-risk tool is chosen, `approval` calls LangGraph `interrupt(payload)`.
   `invoke` returns with `__interrupt__` set; the checkpointer saves state; the
   task row is marked `awaiting_approval`.
3. A human approves via the API/UI. `agent.resume(task_id, decision)` calls
   `graph.invoke(Command(resume=decision), thread_id)` — execution continues from
   the saved checkpoint into `execute` (or `denied`).

> MemorySaver keeps the checkpoint **in-process** (fine for the demo and tests).
> For multi-process deployments, swap in a SQLite/Postgres LangGraph checkpointer.

## Permission model (`app/permissions.py` + `app/registry.py`)

- **Roles** (viewer < analyst < operator < admin); each tool lists `allowed_roles`.
- **Risk levels:** low → run; medium → run (confirm); high → require approval.
- **Pydantic validation:** raw model args are validated against the tool's input
  schema — invalid args never reach a tool.
- **Rate limits:** per-(user, tool) sliding window (in-memory; Redis in prod).

## Observability (`app/tracing.py`)

Each node runs inside an OpenTelemetry span (in-memory exporter for dev/CI). The
trace shows the **exact intermediate decision** that produced the outcome — what
tool was chosen, whether permission passed, whether approval was needed. Swap the
exporter for OTLP to ship to Jaeger/Tempo in production.

## Storage (`app/db.py`)
- `tasks`: id, user, role, request, status, tool, args, answer, trace.
- `audit`: append-only events (plan, permission_ok/denied, awaiting_approval,
  approval_decision, tool_result, tool_error).

## Components

| Module | Responsibility |
|---|---|
| `app/tools/*` | pure tool functions over validated inputs |
| `app/registry.py` | tool metadata: schema, roles, risk, approval, rate limit |
| `app/permissions.py` | role / rate-limit / arg-validation checks |
| `app/llm.py` | planner (test double + real providers) |
| `app/graph.py` | the LangGraph state machine |
| `app/agent.py` | run / resume, trace assembly, persistence |
| `app/tracing.py` | OpenTelemetry setup |
| `app/api.py` | FastAPI endpoints |
| `ui/streamlit_app.py` | approval queue + trace viewer |

## Scaling / extension
- Multi-step plans: let `reflect` loop back to `plan` until the goal is met.
- Durable checkpointer for cross-process resume.
- Move tool execution to Celery for long-running/async tools.
- Add safety analytics: blocked attempts, approval rate, rejected actions.
```
