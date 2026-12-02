from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

KYIV_TZ = ZoneInfo("Europe/Kyiv")

SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SERVER_DIR.parent
ENV_FILE = PROJECT_ROOT / ".env"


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


def _env_optional(name: str) -> str | None:
    raw = os.environ.get(name, "").strip()
    return raw or None


def read_env_file(path: Path = ENV_FILE) -> dict[str, str]:
    """Read KEY=VALUE lines of a .env file. Values are never logged or printed."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def load_env_file(path: Path = ENV_FILE) -> None:
    """Put values from .env into the environment without replacing what is already set."""
    for key, value in read_env_file(path).items():
        os.environ.setdefault(key, value)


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

    # Web Push. Without all three values web subscriptions are stored but nothing is sent to them.
    # VAPID_SUBJECT is mailto:<address> or https://<host of the web app>, without a path.
    vapid_private_key: str | None = field(default_factory=lambda: _env_optional("VAPID_PRIVATE_KEY"), repr=False)
    vapid_public_key: str | None = field(default_factory=lambda: _env_optional("VAPID_PUBLIC_KEY"))
    vapid_subject: str | None = field(default_factory=lambda: _env_optional("VAPID_SUBJECT"))

    # Protection of the subscription endpoint from flooding.
    max_subscriptions: int = field(default_factory=lambda: int(os.environ.get("SVITLO_MAX_SUBSCRIPTIONS", "50000")))
    subscribe_limit: int = field(default_factory=lambda: int(os.environ.get("SVITLO_SUBSCRIBE_LIMIT", "20")))
    subscribe_window_seconds: int = field(
        default_factory=lambda: int(os.environ.get("SVITLO_SUBSCRIBE_WINDOW", "600"))
    )

    # Address lookups one client may make per window (typing a street name makes several).
    address_limit: int = field(default_factory=lambda: int(os.environ.get("SVITLO_ADDRESS_LIMIT", "60")))
    address_window_seconds: int = field(default_factory=lambda: int(os.environ.get("SVITLO_ADDRESS_WINDOW", "600")))

    @property
    def web_push_ready(self) -> bool:
        return bool(self.vapid_private_key and self.vapid_public_key and self.vapid_subject)


def get_settings() -> Settings:
    load_env_file()
    return Settings()
