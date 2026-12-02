from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

KYIV_TZ = ZoneInfo("Europe/Kyiv")

SERVER_DIR = Path(__file__).resolve().parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    # server/cache/ is in .gitignore together with the -wal and -shm files SQLite keeps next to the database.
    db_path: Path = field(
        default_factory=lambda: Path(os.environ.get("SVITLO_DB", SERVER_DIR / "cache" / "svitlo.db"))
    )
    user_agent: str = field(
        default_factory=lambda: os.environ.get(
            "SVITLO_USER_AGENT",
            "SvitloPlaner/0.1 (student hackathon project; reads public outage schedules)",
        )
    )
    # Minimum pause between two requests to the same host, in seconds.
    min_host_interval: float = field(default_factory=lambda: float(os.environ.get("SVITLO_MIN_HOST_INTERVAL", "5")))
    http_timeout: float = field(default_factory=lambda: float(os.environ.get("SVITLO_HTTP_TIMEOUT", "20")))
    scheduler_enabled: bool = field(default_factory=lambda: _env_bool("SVITLO_SCHEDULER", False))
    respect_robots: bool = field(default_factory=lambda: _env_bool("SVITLO_RESPECT_ROBOTS", True))
    cors_origins: list[str] = field(default_factory=lambda: _env_list("SVITLO_CORS_ORIGINS", ["*"]))
    # Days of schedule history kept in the database.
    history_days: int = field(default_factory=lambda: int(os.environ.get("SVITLO_HISTORY_DAYS", "60")))


def get_settings() -> Settings:
    return Settings()
