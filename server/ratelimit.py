"""A small in-memory limit of requests per client.

The client key (an IP address) lives only in the memory of the process for the length of the
window. It is not written to the database or to logs.
"""

from __future__ import annotations

import threading
import time
from collections import deque


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float, max_clients: int = 10000) -> None:
        self._limit = limit
        self._window = window_seconds
        self._max_clients = max_clients
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if len(self._hits) > self._max_clients:
                self._drop_idle(now)
            hits = self._hits.setdefault(client, deque())
            while hits and now - hits[0] >= self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return False
            hits.append(now)
            return True

    def _drop_idle(self, now: float) -> None:
        idle = [client for client, hits in self._hits.items() if not hits or now - hits[-1] >= self._window]
        for client in idle:
            del self._hits[client]
