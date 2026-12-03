"""SQLite storage for pseudonymous user outage reports and official channel signals.

Privacy & retention rules:
- Only (region, queue, state, device_id_hash, created_at) are stored for user reports.
- IP addresses and User-Agent strings are never stored or logged.
- Reports older than `retention_hours` (default 24h) are pruned automatically.
- Total rows in `outage_reports` are capped at `max_reports` (default 200,000).
- Rate limits are enforced per device_id_hash (cooldown + hourly cap), in addition to
  the per-client in-memory IP limiter in router.py.
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from server.config import KYIV_TZ
from server.outage.models import ReportState, TextMessageType

DEFAULT_MAX_REPORTS = 200_000

OUTAGE_SCHEMA = """
CREATE TABLE IF NOT EXISTS outage_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    region TEXT NOT NULL,
    queue TEXT NOT NULL,
    state TEXT NOT NULL,
    device_id_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_outage_reports_rq_time ON outage_reports (region, queue, created_at);
CREATE INDEX IF NOT EXISTS idx_outage_reports_device_time ON outage_reports (device_id_hash, created_at);

CREATE TABLE IF NOT EXISTS outage_channel_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    post_id TEXT NOT NULL,
    region TEXT,
    queues_csv TEXT NOT NULL DEFAULT '',
    signal_type TEXT NOT NULL,
    published_at TEXT NOT NULL,
    url TEXT NOT NULL,
    label_uk TEXT NOT NULL,
    label_en TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.0,
    UNIQUE(channel, post_id)
);
CREATE INDEX IF NOT EXISTS idx_channel_signals_region_time ON outage_channel_signals (region, published_at);
"""


class RateLimitExceeded(Exception):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(f"rate limit exceeded, retry after {retry_after_seconds}s")
        self.retry_after_seconds = max(1, int(retry_after_seconds))


class OutageStoreFull(Exception):
    """Raised when outage_reports reached its safety row cap."""


@dataclass(frozen=True)
class CrowdSummary:
    off_devices: int
    on_devices: int
    earliest_off_at: datetime | None
    latest_report_at: datetime | None


@dataclass(frozen=True)
class ChannelSignal:
    channel: str
    post_id: str
    region: str | None
    queues: tuple[str, ...]
    signal_type: TextMessageType
    published_at: datetime
    url: str
    label_uk: str
    label_en: str
    confidence: float


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


class OutageStore:
    def __init__(
        self,
        db_path: Path | str,
        *,
        cooldown_seconds: int = 120,
        max_per_hour: int = 10,
        retention_hours: int = 24,
        max_reports: int = DEFAULT_MAX_REPORTS,
    ) -> None:
        self._path = str(db_path)
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._cooldown_seconds = max(0, int(cooldown_seconds))
        self._max_per_hour = max(1, int(max_per_hour))
        self._retention_hours = max(1, int(retention_hours))
        self._max_reports = max(1, int(max_reports))
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._last_pruned_at: datetime | None = None
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(OUTAGE_SCHEMA)
            self._conn.commit()
        self.prune_old_reports()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def count_reports(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM outage_reports").fetchone()
            return int(row["n"]) if row else 0

    def prune_old_reports(self, now: datetime | None = None) -> int:
        ts = (now or _now()).astimezone(KYIV_TZ).replace(microsecond=0)
        cutoff = ts - timedelta(hours=self._retention_hours)
        with self._lock:
            cur = self._conn.execute("DELETE FROM outage_reports WHERE created_at < ?", (cutoff.isoformat(),))
            self._conn.commit()
            self._last_pruned_at = ts
            return cur.rowcount

    def add_report(
        self,
        *,
        region: str,
        queue: str,
        state: ReportState,
        device_id_hash: str,
        now: datetime | None = None,
    ) -> None:
        ts = (now or _now()).astimezone(KYIV_TZ).replace(microsecond=0)
        cutoff_hour = ts - timedelta(hours=1)
        cutoff_retention = ts - timedelta(hours=self._retention_hours)

        with self._lock:
            self._conn.execute("DELETE FROM outage_reports WHERE created_at < ?", (cutoff_retention.isoformat(),))

            last_row = self._conn.execute(
                "SELECT created_at FROM outage_reports WHERE device_id_hash=? ORDER BY id DESC LIMIT 1",
                (device_id_hash,),
            ).fetchone()
            if last_row is not None and self._cooldown_seconds > 0:
                last_dt = datetime.fromisoformat(last_row["created_at"])
                elapsed = (ts - last_dt).total_seconds()
                if elapsed < self._cooldown_seconds:
                    raise RateLimitExceeded(int(self._cooldown_seconds - elapsed) + 1)

            hour_row = self._conn.execute(
                "SELECT COUNT(*) AS n, MIN(created_at) AS oldest FROM outage_reports "
                "WHERE device_id_hash=? AND created_at>=?",
                (device_id_hash, cutoff_hour.isoformat()),
            ).fetchone()
            if hour_row is not None and int(hour_row["n"]) >= self._max_per_hour:
                oldest = datetime.fromisoformat(hour_row["oldest"])
                retry = int(((oldest + timedelta(hours=1)) - ts).total_seconds()) + 1
                raise RateLimitExceeded(max(1, retry))

            total_row = self._conn.execute("SELECT COUNT(*) AS n FROM outage_reports").fetchone()
            if total_row is not None and int(total_row["n"]) >= self._max_reports:
                raise OutageStoreFull("outage_reports table reached capacity")

            self._conn.execute(
                "INSERT INTO outage_reports (region, queue, state, device_id_hash, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (region, queue, state, device_id_hash, ts.isoformat()),
            )
            self._conn.commit()

    def crowd_summary(
        self,
        region: str,
        queue: str,
        *,
        window_minutes: int = 10,
        now: datetime | None = None,
    ) -> CrowdSummary:
        ts = (now or _now()).astimezone(KYIV_TZ).replace(microsecond=0)
        if self._last_pruned_at is None or abs((ts - self._last_pruned_at).total_seconds()) >= 900:
            self.prune_old_reports(now=ts)
        since = ts - timedelta(minutes=window_minutes)
        with self._lock:
            rows = self._conn.execute(
                "SELECT state, device_id_hash, created_at FROM outage_reports "
                "WHERE region=? AND queue=? AND created_at>=? ORDER BY id ASC",
                (region, queue, since.isoformat()),
            ).fetchall()

        latest_by_device: dict[str, tuple[str, datetime]] = {}
        latest_any: datetime | None = None
        for row in rows:
            dt = datetime.fromisoformat(row["created_at"])
            latest_by_device[row["device_id_hash"]] = (row["state"], dt)
            if latest_any is None or dt > latest_any:
                latest_any = dt

        off_times = [dt for st, dt in latest_by_device.values() if st == "off"]
        on_count = sum(1 for st, _ in latest_by_device.values() if st == "on")
        return CrowdSummary(
            off_devices=len(off_times),
            on_devices=on_count,
            earliest_off_at=min(off_times) if off_times else None,
            latest_report_at=latest_any,
        )

    def save_channel_signal(self, signal: ChannelSignal) -> bool:
        """Insert a new channel signal or update an edited post when its classification changed."""
        queues_csv = ",".join(signal.queues)
        pub_iso = signal.published_at.astimezone(KYIV_TZ).replace(microsecond=0).isoformat()
        with self._lock:
            existing = self._conn.execute(
                "SELECT region, queues_csv, signal_type FROM outage_channel_signals WHERE channel=? AND post_id=?",
                (signal.channel, signal.post_id),
            ).fetchone()
            if existing is not None:
                if (
                    existing["region"] == signal.region
                    and existing["queues_csv"] == queues_csv
                    and existing["signal_type"] == signal.signal_type
                ):
                    return False
                self._conn.execute(
                    "UPDATE outage_channel_signals SET region=?, queues_csv=?, signal_type=?, "
                    "published_at=?, url=?, label_uk=?, label_en=?, confidence=? "
                    "WHERE channel=? AND post_id=?",
                    (
                        signal.region,
                        queues_csv,
                        signal.signal_type,
                        pub_iso,
                        signal.url,
                        signal.label_uk,
                        signal.label_en,
                        signal.confidence,
                        signal.channel,
                        signal.post_id,
                    ),
                )
                self._conn.commit()
                return True

            cur = self._conn.execute(
                "INSERT INTO outage_channel_signals "
                "(channel, post_id, region, queues_csv, signal_type, published_at, url, label_uk, label_en, confidence)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    signal.channel,
                    signal.post_id,
                    signal.region,
                    queues_csv,
                    signal.signal_type,
                    pub_iso,
                    signal.url,
                    signal.label_uk,
                    signal.label_en,
                    signal.confidence,
                ),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def recent_channel_signals(
        self,
        region: str,
        *,
        lookback_hours: int = 6,
        now: datetime | None = None,
    ) -> list[ChannelSignal]:
        ts = (now or _now()).astimezone(KYIV_TZ).replace(microsecond=0)
        since = ts - timedelta(hours=lookback_hours)
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM outage_channel_signals "
                "WHERE (region=? OR region IS NULL) AND published_at>=? ORDER BY published_at ASC",
                (region, since.isoformat()),
            ).fetchall()

        out: list[ChannelSignal] = []
        for row in rows:
            queues = tuple(q for q in row["queues_csv"].split(",") if q)
            out.append(
                ChannelSignal(
                    channel=row["channel"],
                    post_id=row["post_id"],
                    region=row["region"],
                    queues=queues,
                    signal_type=row["signal_type"],
                    published_at=datetime.fromisoformat(row["published_at"]),
                    url=row["url"],
                    label_uk=row["label_uk"],
                    label_en=row["label_en"],
                    confidence=float(row["confidence"]),
                )
            )
        return out
