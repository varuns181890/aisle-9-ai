"""SQLAlchemy ORM models for persistent event, task, and command history."""

from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


class SimulationRunRecord(Base):
    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(120), nullable=False, default="Night Shift Session")
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    total_steps = Column(Integer, default=0)
    deliveries_completed = Column(Integer, default=0)
    collision_count = Column(Integer, default=0)


class EventRecord(Base):
    __tablename__ = "simulation_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(Integer, nullable=True, index=True)
    event_seq = Column(Integer, nullable=False)
    step = Column(Integer, nullable=False)
    event_type = Column(String(64), nullable=False, index=True)
    robot_id = Column(String(32), nullable=True, index=True)
    task_id = Column(String(64), nullable=True)
    severity = Column(String(16), nullable=False, default="INFO")
    message = Column(Text, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(String(64), nullable=False)


class CommandRecord(Base):
    __tablename__ = "command_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    raw_text = Column(Text, nullable=False)
    intent = Column(String(48), nullable=False)
    valid = Column(Integer, nullable=False, default=0)
    executed = Column(Integer, nullable=False, default=0)
    robot_id = Column(String(32), nullable=True)
    explanation = Column(Text, nullable=False, default="")
    payload = Column(JSON, nullable=True)
    created_at = Column(String(64), nullable=False)


def normalize_database_url(raw_url: str) -> str:
    """
    Normalize Render/Heroku PostgreSQL URLs for SQLAlchemy 2.0/2.1+.

    SQLAlchemy 2.1 defaults bare `postgresql://` URLs to `psycopg` (v3) while
    older environments may only have `psycopg2` installed. Explicitly choose
    the installed driver so imports never fail with ModuleNotFoundError.
    """
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        if importlib.util.find_spec("psycopg") is not None:
            url = "postgresql+psycopg://" + url[len("postgresql://") :]
        elif importlib.util.find_spec("psycopg2") is not None:
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _make_engine() -> Engine:
    url = normalize_database_url(settings.database_url)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker[Session]] = None


def get_session() -> Session:
    if _session_factory is None:
        init_db()
    assert _session_factory is not None
    return _session_factory()


def init_db() -> None:
    """Lazily initialize database engine and create tables (never runs at import time)."""
    global _engine, _session_factory
    if _engine is None:
        _engine = _make_engine()
        _session_factory = sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=_engine)
