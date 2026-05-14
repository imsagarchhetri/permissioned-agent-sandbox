"""Mock ticket-creation API — a HIGH-risk, side-effecting action (needs approval)."""
from __future__ import annotations

import uuid

from ..schemas import CreateTicketInput


def run_create_ticket(inp: CreateTicketInput) -> str:
    ticket_id = "TICK-" + uuid.uuid4().hex[:6].upper()
    return (f"created ticket {ticket_id}: '{inp.title}' "
            f"(priority={inp.priority})")
