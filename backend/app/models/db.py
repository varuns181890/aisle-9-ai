"""SQLAlchemy ORM models for persistent event, task, and command history."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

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


def _make_engine():
    url = settings.database_url
    # Render Postgres URLs may start with postgres://; normalize for SQLAlchemy 2.x
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
