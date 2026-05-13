"""SQLAlchemy storage: task state + audit log (every decision, approval, result)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from sqlalchemy import DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


class TaskRecord(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    user: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(32))
    request: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), index=True)
    tool: Mapped[str] = mapped_column(String(64), default="")
    args_json: Mapped[str] = mapped_column(Text, default="{}")
    answer: Mapped[str] = mapped_column(Text, default="")
    trace_json: Mapped[str] = mapped_column(Text, default="[]")


class AuditEvent(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    task_id: Mapped[str] = mapped_column(String(64), index=True)
    event: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str] = mapped_column(Text, default="")


@lru_cache
def get_engine():
    s = get_settings()
    if s.database_url.startswith("sqlite"):
        Path("./data").mkdir(exist_ok=True)
        return create_engine(s.database_url, connect_args={"check_same_thread": False})
    return create_engine(s.database_url, pool_pre_ping=True)


@lru_cache
def get_sessionmaker():
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def init_db():
    Base.metadata.create_all(get_engine())


def audit(task_id: str, event: str, detail: str = ""):
    with get_sessionmaker()() as s:
        s.add(AuditEvent(task_id=task_id, event=event, detail=detail))
        s.commit()


def save_task(task_id, user, role, request, status, tool="", args=None,
              answer="", trace=None):
    with get_sessionmaker()() as s:
        rec = s.get(TaskRecord, task_id)
        if rec is None:
            rec = TaskRecord(id=task_id, user=user, role=role, request=request,
                             status=status)
            s.add(rec)
        rec.status = status
        rec.tool = tool
        rec.args_json = json.dumps(args or {})
        rec.answer = answer
        rec.trace_json = json.dumps(trace or [])
        s.commit()


def get_task(task_id: str) -> TaskRecord | None:
    with get_sessionmaker()() as s:
        return s.get(TaskRecord, task_id)


def tasks_by_status(status: str) -> list[TaskRecord]:
    with get_sessionmaker()() as s:
        from sqlalchemy import select
        return list(s.execute(select(TaskRecord).where(TaskRecord.status == status)).scalars())
