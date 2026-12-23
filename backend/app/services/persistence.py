"""Non-blocking persistence service for events and command audit logs."""

from __future__ import annotations

import logging
from typing import Optional

from app.models.db import CommandRecord, EventRecord, SessionLocal, SimulationRunRecord, init_db
from app.models.domain import ParsedCommand, SimulationEvent

logger = logging.getLogger(__name__)


class PersistenceService:
    def __init__(self) -> None:
        self.enabled = False
        self.run_id: Optional[int] = None

    def initialize(self) -> None:
        try:
            init_db()
            with SessionLocal() as db:
                run = SimulationRunRecord(name="AISLE 9 AI Live Session")
                db.add(run)
                db.commit()
                db.refresh(run)
                self.run_id = run.id
            self.enabled = True
        except Exception as exc:
            logger.warning("Database persistence unavailable, continuing in-memory: %s", exc)
            self.enabled = False

    def save_event(self, event: SimulationEvent) -> None:
        if not self.enabled:
            return
        try:
            with SessionLocal() as db:
                db.add(
                    EventRecord(
                        run_id=self.run_id,
                        event_seq=event.id,
                        step=event.step,
                        event_type=event.event_type.value,
                        robot_id=event.robot_id,
                        task_id=event.task_id,
                        severity=event.severity,
                        message=event.message,
                        details=event.details,
                        created_at=event.timestamp,
                    )
                )
                db.commit()
        except Exception as exc:
            logger.debug("Event persistence skipped: %s", exc)

    def save_command(self, cmd: ParsedCommand) -> None:
        if not self.enabled:
            return
        try:
            with SessionLocal() as db:
                db.add(
                    CommandRecord(
                        raw_text=cmd.sanitized_text or cmd.raw_text,
                        intent=cmd.intent.value,
                        valid=1 if cmd.valid else 0,
                        executed=1 if cmd.executed else 0,
                        robot_id=cmd.robot_id,
                        explanation=cmd.explanation,
                        payload=cmd.structured_task,
                        created_at=cmd.timestamp,
                    )
                )
                db.commit()
        except Exception as exc:
            logger.debug("Command persistence skipped: %s", exc)
