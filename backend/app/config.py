"""Configuration loaded from environment variables with safe development defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _parse_origins(raw: str) -> list[str]:
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


@dataclass(frozen=True)
class Settings:
    app_name: str = "AISLE 9 AI"
    app_version: str = "1.0.0"
    environment: str = os.getenv("ENVIRONMENT", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./aisle9.db")
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
            )
        )
    )
    default_tick_ms: int = int(os.getenv("DEFAULT_TICK_MS", "550"))
    max_wait_ticks: int = int(os.getenv("MAX_WAIT_TICKS", "12"))
    planning_horizon: int = int(os.getenv("PLANNING_HORIZON", "60"))
    max_command_length: int = int(os.getenv("MAX_COMMAND_LENGTH", "300"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()
