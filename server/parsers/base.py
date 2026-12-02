from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from server.models import DaySchedule


class ParseError(Exception):
    """The source answered, but the content is not in the format the parser knows."""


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


class SourceParser(ABC):
    """One source of schedules. Parsing is pure: bytes in, normalized schedules out."""

    info: SourceInfo

    @abstractmethod
    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        raise NotImplementedError
