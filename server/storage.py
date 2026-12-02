"""SQLite storage: schedule versions with full history, change events, fetch log, push subscriptions."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime
from pathlib import Path
from typing import Any

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, Slot

SCHEMA = """
CREATE TABLE IF NOT EXISTS schedule_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    region TEXT NOT NULL,
    provider TEXT NOT NULL,
    queue TEXT NOT NULL,
    date TEXT NOT NULL,
    status TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'official',
    slots_json TEXT NOT NULL,
    source_url TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    source_updated_at TEXT,
    version_hash TEXT NOT NULL,
    is_current INTEGER NOT NULL DEFAULT 1,
    last_seen_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_versions_key ON schedule_versions (region, provider, queue, date, is_current);
CREATE INDEX IF NOT EXISTS idx_versions_date ON schedule_versions (date);

CREATE TABLE IF NOT EXISTS change_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    region TEXT NOT NULL,
    provider TEXT NOT NULL,
    queue TEXT NOT NULL,
    date TEXT NOT NULL,
    old_hash TEXT,
    new_hash TEXT NOT NULL,
    old_slots_json TEXT,
    new_slots_json TEXT NOT NULL,
    old_status TEXT,
    new_status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_changes_key ON change_events (region, provider, queue, date);
CREATE INDEX IF NOT EXISTS idx_changes_created ON change_events (created_at);

CREATE TABLE IF NOT EXISTS fetch_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ok INTEGER NOT NULL,
    http_status INTEGER,
    error TEXT,
    schedules INTEGER NOT NULL DEFAULT 0,
    changes INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_fetch_source ON fetch_log (source_id, id);

CREATE TABLE IF NOT EXISTS push_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE,
    keys_json TEXT,
    region TEXT NOT NULL,
    provider TEXT NOT NULL,
    queue TEXT NOT NULL,
    lang TEXT NOT NULL DEFAULT 'uk',
    lead_minutes INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_push_key ON push_subscriptions (region, provider, queue);
"""


class ChangeKind:
    published = "published"
    changed = "changed"


@dataclass(frozen=True)
class ChangeEvent:
    id: int
    kind: str
    region: str
    provider: str
    queue: str
    date: date_type
    old_hash: str | None
    new_hash: str
    old_slots: list[Slot] | None
    new_slots: list[Slot]
    old_status: ScheduleStatus | None
    new_status: ScheduleStatus
    created_at: datetime


@dataclass(frozen=True)
class StoredSchedule:
    schedule: DaySchedule
    is_current: bool
    last_seen_at: datetime


@dataclass(frozen=True)
class Subscription:
    id: int
    kind: str
    token: str
    keys: dict[str, Any] | None
    region: str
    provider: str
    queue: str
    lang: str


def _slots_to_json(slots: list[Slot]) -> str:
    return json.dumps([slot.model_dump(mode="json") for slot in slots], ensure_ascii=False)


def _slots_from_json(raw: str) -> list[Slot]:
    return [Slot(**item) for item in json.loads(raw)]


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


class Storage:
    def __init__(self, db_path: Path | str) -> None:
        self._path = str(db_path)
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---- schedules -------------------------------------------------------

    def _row_to_schedule(self, row: sqlite3.Row) -> DaySchedule:
        return DaySchedule(
            region=row["region"],
            provider=row["provider"],
            queue=row["queue"],
            date=date_type.fromisoformat(row["date"]),
            slots=_slots_from_json(row["slots_json"]),
            status=ScheduleStatus(row["status"]),
            kind=ScheduleKind(row["kind"]),
            source_url=row["source_url"],
            fetched_at=datetime.fromisoformat(row["fetched_at"]),
            source_updated_at=(
                datetime.fromisoformat(row["source_updated_at"]) if row["source_updated_at"] else None
            ),
            version_hash=row["version_hash"],
        )

    def save_schedule(self, schedule: DaySchedule, now: datetime | None = None) -> ChangeEvent | None:
        """Store a freshly parsed schedule.

        Returns a ChangeEvent when the schedule is new for this key or differs from the
        current version, otherwise None. Previous versions are never deleted here.
        """
        now = now or _now()
        key = (schedule.region, schedule.provider, schedule.queue, schedule.date.isoformat())
        with self._lock:
            current = self._conn.execute(
                "SELECT * FROM schedule_versions WHERE region=? AND provider=? AND queue=? AND date=? "
                "AND is_current=1 ORDER BY id DESC LIMIT 1",
                key,
            ).fetchone()

            if current is not None and current["version_hash"] == schedule.version_hash:
                self._conn.execute(
                    "UPDATE schedule_versions SET last_seen_at=?, fetched_at=?, source_updated_at=? WHERE id=?",
                    (
                        now.isoformat(),
                        schedule.fetched_at.isoformat(),
                        schedule.source_updated_at.isoformat() if schedule.source_updated_at else None,
                        current["id"],
                    ),
                )
                self._conn.commit()
                return None

            if current is not None:
                self._conn.execute("UPDATE schedule_versions SET is_current=0 WHERE id=?", (current["id"],))

            self._conn.execute(
                "INSERT INTO schedule_versions (region, provider, queue, date, status, kind, slots_json, "
                "source_url, fetched_at, source_updated_at, version_hash, is_current, last_seen_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
                (
                    *key,
                    schedule.status.value,
                    schedule.kind.value,
                    _slots_to_json(schedule.slots),
                    schedule.source_url,
                    schedule.fetched_at.isoformat(),
                    schedule.source_updated_at.isoformat() if schedule.source_updated_at else None,
                    schedule.version_hash,
                    now.isoformat(),
                ),
            )
            kind = ChangeKind.published if current is None else ChangeKind.changed
            cursor = self._conn.execute(
                "INSERT INTO change_events (kind, region, provider, queue, date, old_hash, new_hash, "
                "old_slots_json, new_slots_json, old_status, new_status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    kind,
                    *key,
                    current["version_hash"] if current is not None else None,
                    schedule.version_hash,
                    current["slots_json"] if current is not None else None,
                    _slots_to_json(schedule.slots),
                    current["status"] if current is not None else None,
                    schedule.status.value,
                    now.isoformat(),
                ),
            )
            self._conn.commit()
            event_id = int(cursor.lastrowid or 0)

        return ChangeEvent(
            id=event_id,
            kind=kind,
            region=schedule.region,
            provider=schedule.provider,
            queue=schedule.queue,
            date=schedule.date,
            old_hash=current["version_hash"] if current is not None else None,
            new_hash=schedule.version_hash,
            old_slots=_slots_from_json(current["slots_json"]) if current is not None else None,
            new_slots=schedule.slots,
            old_status=ScheduleStatus(current["status"]) if current is not None else None,
            new_status=schedule.status,
            created_at=now,
        )

    def current_schedules(
        self,
        region: str,
        provider: str | None = None,
        queue: str | None = None,
        date_from: date_type | None = None,
        date_to: date_type | None = None,
    ) -> list[DaySchedule]:
        sql = "SELECT * FROM schedule_versions WHERE is_current=1 AND region=?"
        params: list[Any] = [region]
        if provider:
            sql += " AND provider=?"
            params.append(provider)
        if queue:
            sql += " AND queue=?"
            params.append(queue)
        if date_from:
            sql += " AND date>=?"
            params.append(date_from.isoformat())
        if date_to:
            sql += " AND date<=?"
            params.append(date_to.isoformat())
        sql += " ORDER BY date, provider, queue"
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_schedule(row) for row in rows]

    def schedule_history(self, region: str, provider: str, queue: str, day: date_type) -> list[StoredSchedule]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM schedule_versions WHERE region=? AND provider=? AND queue=? AND date=? ORDER BY id",
                (region, provider, queue, day.isoformat()),
            ).fetchall()
        return [
            StoredSchedule(
                schedule=self._row_to_schedule(row),
                is_current=bool(row["is_current"]),
                last_seen_at=datetime.fromisoformat(row["last_seen_at"]),
            )
            for row in rows
        ]

    def known_queues(self, region: str, provider: str) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT DISTINCT queue FROM schedule_versions WHERE region=? AND provider=?",
                (region, provider),
            ).fetchall()
        return sorted((row["queue"] for row in rows), key=queue_sort_key)

    # ---- change events ---------------------------------------------------

    def _row_to_event(self, row: sqlite3.Row) -> ChangeEvent:
        return ChangeEvent(
            id=row["id"],
            kind=row["kind"],
            region=row["region"],
            provider=row["provider"],
            queue=row["queue"],
            date=date_type.fromisoformat(row["date"]),
            old_hash=row["old_hash"],
            new_hash=row["new_hash"],
            old_slots=_slots_from_json(row["old_slots_json"]) if row["old_slots_json"] else None,
            new_slots=_slots_from_json(row["new_slots_json"]),
            old_status=ScheduleStatus(row["old_status"]) if row["old_status"] else None,
            new_status=ScheduleStatus(row["new_status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def list_changes(
        self,
        region: str,
        provider: str | None = None,
        queue: str | None = None,
        since_id: int = 0,
        date_from: date_type | None = None,
        limit: int = 200,
    ) -> list[ChangeEvent]:
        sql = "SELECT * FROM change_events WHERE region=? AND id>?"
        params: list[Any] = [region, since_id]
        if provider:
            sql += " AND provider=?"
            params.append(provider)
        if queue:
            sql += " AND queue=?"
            params.append(queue)
        if date_from:
            sql += " AND date>=?"
            params.append(date_from.isoformat())
        sql += " ORDER BY id LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_event(row) for row in rows]

    def last_change(self, region: str, provider: str, queue: str, day: date_type) -> ChangeEvent | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM change_events WHERE region=? AND provider=? AND queue=? AND date=? AND kind=? "
                "ORDER BY id DESC LIMIT 1",
                (region, provider, queue, day.isoformat(), ChangeKind.changed),
            ).fetchone()
        return self._row_to_event(row) if row else None

    def changes_count(self, region: str, provider: str, queue: str, day: date_type) -> int:
        """How many times the schedule of this day was replaced after its first publication."""
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM change_events WHERE region=? AND provider=? AND queue=? AND date=? "
                "AND kind=?",
                (region, provider, queue, day.isoformat(), ChangeKind.changed),
            ).fetchone()
        return int(row["n"])

    # ---- fetch log -------------------------------------------------------

    def log_fetch(
        self,
        source_id: str,
        started_at: datetime,
        ok: bool,
        http_status: int | None = None,
        error: str | None = None,
        schedules: int = 0,
        changes: int = 0,
        duration_ms: int = 0,
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO fetch_log (source_id, started_at, ok, http_status, error, schedules, changes, "
                "duration_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (source_id, started_at.isoformat(), int(ok), http_status, error, schedules, changes, duration_ms),
            )
            self._conn.commit()

    def source_status(self, source_id: str) -> dict[str, Any]:
        with self._lock:
            last = self._conn.execute(
                "SELECT * FROM fetch_log WHERE source_id=? ORDER BY id DESC LIMIT 1", (source_id,)
            ).fetchone()
            last_ok = self._conn.execute(
                "SELECT * FROM fetch_log WHERE source_id=? AND ok=1 ORDER BY id DESC LIMIT 1", (source_id,)
            ).fetchone()
        return {
            "last_attempt_at": last["started_at"] if last else None,
            "last_attempt_ok": bool(last["ok"]) if last else None,
            "last_error": last["error"] if last and not last["ok"] else None,
            "last_success_at": last_ok["started_at"] if last_ok else None,
        }

    # ---- push subscriptions ----------------------------------------------

    def upsert_subscription(
        self,
        kind: str,
        token: str,
        region: str,
        provider: str,
        queue: str,
        lang: str = "uk",
        keys: dict[str, Any] | None = None,
        lead_minutes: int | None = None,
    ) -> None:
        now = _now().isoformat()
        with self._lock:
            self._conn.execute(
                "INSERT INTO push_subscriptions (kind, token, keys_json, region, provider, queue, lang, "
                "lead_minutes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(token) DO UPDATE SET kind=excluded.kind, keys_json=excluded.keys_json, "
                "region=excluded.region, provider=excluded.provider, queue=excluded.queue, "
                "lang=excluded.lang, lead_minutes=excluded.lead_minutes, updated_at=excluded.updated_at",
                (
                    kind,
                    token,
                    json.dumps(keys) if keys else None,
                    region,
                    provider,
                    queue,
                    lang,
                    lead_minutes,
                    now,
                    now,
                ),
            )
            self._conn.commit()

    def has_subscription(self, token: str) -> bool:
        with self._lock:
            row = self._conn.execute("SELECT 1 FROM push_subscriptions WHERE token=?", (token,)).fetchone()
        return row is not None

    def count_subscriptions(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM push_subscriptions").fetchone()
        return int(row["n"])

    def delete_subscription(self, token: str) -> bool:
        with self._lock:
            cursor = self._conn.execute("DELETE FROM push_subscriptions WHERE token=?", (token,))
            self._conn.commit()
            return cursor.rowcount > 0

    def subscriptions_for(self, region: str, provider: str, queue: str) -> list[Subscription]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM push_subscriptions WHERE region=? AND provider=? AND queue=?",
                (region, provider, queue),
            ).fetchall()
        return [
            Subscription(
                id=row["id"],
                kind=row["kind"],
                token=row["token"],
                keys=json.loads(row["keys_json"]) if row["keys_json"] else None,
                region=row["region"],
                provider=row["provider"],
                queue=row["queue"],
                lang=row["lang"],
            )
            for row in rows
        ]


def queue_sort_key(queue: str) -> tuple[Any, ...]:
    """Sort "2.1" before "10.1" and keep non-numeric names at the end."""
    parts: list[Any] = []
    for part in queue.replace(",", ".").split("."):
        parts.append((0, int(part)) if part.isdigit() else (1, part))
    return tuple(parts)
