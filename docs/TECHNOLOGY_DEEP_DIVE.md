# Technology Deep Dive - Permissioned Tool-Using Agent Sandbox

This project is about controlling agent action. A tool-using agent can do much more than generate text: it can calculate, search files, query data, create tickets, call APIs, and eventually modify real systems. That power changes the engineering problem. The question is no longer only "can the model answer?" It becomes "what is the model allowed to do, under which identity, with which arguments, under which rate limit, and with which audit trail?" The Permissioned Agent Sandbox teaches those controls.

The orchestration technology is LangGraph. LangGraph models an agent as a state machine rather than a single prompt loop. This matters because tool use has phases: intake, planning, permission check, possible approval, tool execution, and finalization. Each phase can be represented as a node. The graph makes control flow explicit. Instead of hoping the model follows instructions, the system decides which node runs next based on validated state.

The phrase "model proposes, system disposes" is the project's central rule. The model may suggest a tool and arguments, but deterministic code decides whether that suggestion is valid. This separation is crucial. A model is not an authorization engine. It should not be trusted to decide whether a user can create a ticket, query a CSV, or access a file. The system checks role permissions, argument schema, rate limits, risk level, and approval requirements before any tool runs.

Pydantic provides the tool schemas. Each tool has an expected argument shape. A calculator may need an expression. A file search may need a query and optional path. A CSV query may need a table and filter. A ticket creation tool may need title, severity, and description. Pydantic validation prevents malformed tool calls from reaching execution. This catches both model mistakes and user attempts to smuggle unsafe data into arguments.

Role-based authorization controls who may use which tools. A viewer may be allowed to search files but not query sensitive CSV data. An analyst may run calculations and data queries. An operator may create tickets. These roles are enforced outside the model. In a production system, roles would come from identity providers such as Azure AD, Okta, or internal auth services. The project keeps roles local so the security mechanics are easy to see.

Risk classification controls whether human approval is required. Low-risk tools can execute immediately after validation. High-risk tools, such as creating tickets or mutating systems, can pause for approval. This is a pragmatic way to introduce human-in-the-loop governance. You do not want a human approving every calculator call, but you also do not want an autonomous agent making every operational change without oversight.

LangGraph interruption is used for human approval. The graph can pause at an approval node and resume later from saved state. This is more robust than simply returning "please approve" and losing context. A paused task has an ID, stored state, proposed action, arguments, and audit history. A human can approve, reject, or modify arguments. The graph then resumes with the updated decision. This is the difference between a chat UI and a workflow engine.

The storage layer uses SQLAlchemy with SQLite locally and a Postgres path for production. It stores task state and audit records. State persistence is necessary for approval because the task may wait minutes or hours. Audit persistence is necessary because tool use needs accountability. When an agent runs a tool, operators should know who requested it, what role they had, what arguments were proposed, whether approval was required, who approved it, and what result came back.

OpenTelemetry tracing gives the workflow an operational view. Each graph node can produce a span. A trace shows the path through intake, planning, permission check, approval, execution, and finalization. This is different from audit logging. Audit logs answer compliance questions. Traces answer debugging and performance questions. If a task is slow or denied unexpectedly, a trace helps engineers locate the node responsible.

The tool catalog is intentionally small: calculator, sandboxed file search, CSV queries, mock web search, and ticket creation. Each tool teaches a different class of risk. Calculator is deterministic and low risk. File search introduces filesystem boundaries. CSV query introduces data access. Web search introduces external information. Ticket creation introduces side effects. Together, they show how a tool ecosystem needs varied controls rather than one universal policy.

Rate limiting protects tools from abuse and loops. Agents can make mistakes. A poorly planned tool loop can call the same tool repeatedly. A malicious user can ask the agent to trigger many operations. Rate limits make those failures bounded. The project checks limits before execution and records denials. In production, rate limits may be per user, role, tenant, tool, or feature.

FastAPI exposes tasks and decisions through service endpoints. This is how the graph becomes an application. A user submits a task, receives a task ID, and later posts an approval decision. Streamlit provides the approval queue and trace viewer. The UI is important because human-in-the-loop systems need a clear surface for pending decisions. Approvers should see the request, proposed tool, arguments, risk, and history.

The deterministic test planner makes the project keyless and testable. It simulates tool planning without a provider. That lets tests cover permission checks, approval pause/resume, rejection, modification, rate limiting, and tracing. A live LLM planner can be added later, but the safety envelope is already tested. This is the correct order: build deterministic controls first, then put a model inside them.

## How To Follow This Project

Begin with the graph diagram or `app/graph.py`. Trace the state transitions without running the app. Identify where the model has influence and where deterministic code takes over. Then inspect the Pydantic tool schemas. For each tool, ask what bad argument a model might produce and how validation should respond.

Next, run the tests that cover low-risk execution and high-risk approval. Watch how a calculator request moves directly to execution while a ticket request pauses. Then use the API or Streamlit UI to approve, reject, and modify a pending tool call. This will make the checkpoint and resume behavior concrete.

After that, read the permission and rate-limit code. Try submitting the same task as different roles. Notice that authorization is not prompt wording; it is code. Then inspect the audit log and trace output. Ask which questions each one answers. Audit explains who did what and why it was allowed. Tracing explains how the workflow moved and where time was spent.

To finish, replace one deterministic tool with a realistic integration in your mind, such as Jira, GitHub, or MS Graph. The project will make sense when you can say exactly where identity, schema validation, approval, rate limits, execution, audit, and tracing should live for that new tool.
