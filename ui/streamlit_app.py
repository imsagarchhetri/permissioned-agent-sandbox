"""Approval queue + trace viewer.

    streamlit run ui/streamlit_app.py
Talks to the FastAPI service (AGENT_API_URL, default http://localhost:8000).
"""
from __future__ import annotations

import os

import requests
import streamlit as st

API = os.getenv("AGENT_API_URL", "http://localhost:8000")

st.set_page_config(page_title="Permissioned Agent Sandbox", layout="wide")
st.title(" Permissioned Agent Sandbox")

tab_run, tab_approvals, tab_trace = st.tabs(["Run task", "Approvals", "Trace"])

with tab_run:
    request = st.text_input("Request", "create a ticket for the login outage")
    role = st.selectbox("Role", ["viewer", "analyst", "operator", "admin"], index=2)
    if st.button("Submit", type="primary"):
        r = requests.post(f"{API}/v1/tasks",
                          json={"request": request, "role": role}).json()
        st.session_state["last_task"] = r["task_id"]
        st.write(f"**Status:** {r['status']}")
        if r.get("tool_call"):
            st.json(r["tool_call"])
        if r["answer"]:
            st.success(r["answer"])
        elif r["status"] == "awaiting_approval":
            st.warning("Routed to human approval — see the Approvals tab.")

with tab_approvals:
    pending = requests.get(f"{API}/v1/approvals").json()
    st.caption(f"{len(pending)} task(s) awaiting approval")
    for p in pending:
        with st.expander(f"{p['tool']} — {p['request'][:60]} ({p['role']})"):
            st.json(p["args"])
            c1, c2 = st.columns(2)
            if c1.button(" Approve", key=f"a{p['task_id']}"):
                res = requests.post(f"{API}/v1/tasks/{p['task_id']}/decision",
                                    json={"action": "approve"}).json()
                st.success(res["answer"]); st.rerun()
            if c2.button(" Reject", key=f"r{p['task_id']}"):
                requests.post(f"{API}/v1/tasks/{p['task_id']}/decision",
                              json={"action": "reject"}); st.rerun()

with tab_trace:
    tid = st.text_input("Task id", st.session_state.get("last_task", ""))
    if tid:
        t = requests.get(f"{API}/v1/tasks/{tid}").json()
        st.write(f"**Status:** {t['status']}  ·  **Tool:** {t['tool']}")
        st.subheader("Execution trace (OpenTelemetry spans)")
        for s in t["trace"]:
            st.write(f"`{s['name']}`  ·  {s['duration_ms']} ms  ·  {s.get('attributes', {})}")
