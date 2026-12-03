from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from server.models import DaySchedule


class ParseError(Exception):
    """The source answered, but the content is not in the format the parser knows."""


STANDARD_SUBQUEUES: tuple[str, ...] = (
    "1.1",
    "1.2",
    "2.1",
    "2.2",
    "3.1",
    "3.2",
    "4.1",
    "4.2",
    "5.1",
    "5.2",
    "6.1",
    "6.2",
)


@dataclass(frozen=True)
class SourceInfo:
    source_id: str
    region: str
    provider: str
    provider_name_uk: str
    provider_name_en: str
    # What the server requests.
    url: str
    # What a person can open to check the schedule on the official page.
    public_url: str
    # Short label for "Джерело: ..." in the client.
    label_uk: str
    label_en: str
    poll_minutes: int = 10
    # Canonical queues returned by /v1/regions when the DB has no schedules yet.
    default_queues: tuple[str, ...] = STANDARD_SUBQUEUES


class SourceParser(ABC):
    """One source of schedules. Parsing is pure: bytes in, normalized schedules out.

    Most sources are one address: implement `parse`. A source that needs several requests
    (for example one per queue) overrides `urls` and, if the answers must be read together,
    `parse_many`. All addresses of one poll are requested one after another through the
    polite fetcher; if any of them fails, the whole poll fails and nothing is stored.
    """

    info: SourceInfo

    @abstractmethod
    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        raise NotImplementedError

    def urls(self) -> list[str]:
        return [self.info.url]

    def follow_up_urls(self, responses: list[tuple[str, bytes]]) -> list[str]:
        """Optional second-stage URLs derived from the initial `urls()` responses (e.g. CMS list -> details)."""
        return []

    def parse_many(self, responses: list[tuple[str, bytes]], fetched_at: datetime) -> list[DaySchedule]:
        """Schedules from all answers of one poll, given as (url, body) in the order of `urls()`."""
        schedules: list[DaySchedule] = []
        for _url, raw in responses:
            schedules.extend(self.parse(raw, fetched_at))
        return schedules
