# Permissioned Tool-Using Agent Sandbox

A secure, observable, and permission-driven sandbox for orchestrating LLM agents. 

## Overview
This project provides a robust environment where LLM agents can utilize various tools (e.g., calculator, file search, CSV queries, mocked web search, ticket creation), but **every tool invocation is strictly governed by role-based permissions, rate limits, audit logs, and Human-in-the-Loop (HITL) approval for sensitive actions**. 

The core philosophy is: **The model proposes; the system disposes.**

## Architecture & Tech Stack
- **Orchestration**: LangGraph state machine with explicit `interrupt` nodes for HITL.
- **Validation**: Pydantic schemas enforce strict typing *before* any tool runs.
- **API**: FastAPI.
- **Storage & Auditing**: SQLAlchemy / PostgreSQL (Prod) / SQLite (Dev).
- **Observability**: OpenTelemetry spans attached to every LangGraph node execution.
- **UI**: Streamlit (acts as an approval queue and trace viewer).

## Setup & Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Running Locally (Development)
You can run the full environment locally with a deterministic `test` planner, SQLite storage, and in-memory OTel tracing:

```bash
# Start the API
uvicorn app.api:app --reload

# Start the Approval Dashboard
streamlit run ui/streamlit_app.py
```

## Submitting Tasks
Submit a low-risk task (executes immediately):
```bash
curl -s localhost:8000/v1/tasks -H 'content-type: application/json' \
  -d '{"request":"calculate 2*(3+4)","role":"analyst"}'
```

Submit a high-risk task (pauses for human approval):
```bash
curl -s localhost:8000/v1/tasks -d '{"request":"create a ticket","role":"operator"}' -H 'content-type: application/json'

# Approve it:
curl -s localhost:8000/v1/tasks/<id>/decision -d '{"action":"approve"}' -H 'content-type: application/json'
```

## How It Works
1. **Intake**: A user submits a prompt and their assigned `role`.
2. **Plan**: The LLM selects exactly one tool.
3. **Permission Check**: The system validates the role, checks rate limits, and validates the LLM's raw output against the tool's Pydantic schema.
4. **Approval (If High-Risk)**: The graph pauses and checkpoints its state. A human must explicitly approve, reject, or modify the arguments before the graph resumes.
5. **Execute Tool**: The tool runs and returns the result.
6. **Finalize**: The result is sent back, and the entire flow is captured as an OpenTelemetry trace and stored in the database audit log.
