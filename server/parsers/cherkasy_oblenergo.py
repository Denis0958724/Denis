"""Cherkasy Oblast: Cherkasyoblenergo official CMS API parser.

Endpoints (allowed by robots.txt: User-agent: * / Allow: /):
1. List:   https://www.cherkasyoblenergo.com/api/v1/posts/main?lang=uk&limit=20
2. Detail: https://www.cherkasyoblenergo.com/api/v1/posts/{slug}?lang=uk

Because fetching requires listing recent GPV post slugs and then fetching the relevant post
bodies, this module provides:
- `select_gpv_slugs(raw_list)` to choose recent GPV (household) post slugs (excluding industrial GOP);
- `CherkasyOblenergoParser.parse(raw_bundle, fetched_at)` which parses either a single post JSON
  (`{"data": {...}}`) or a bundle of fetched post objects (`{"posts": [...]}`) and merges partial
  update posts ("Оновлено графік ...") onto their same-day base schedule without dropping earlier
  hours or unmentioned subqueues.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime
from typing import Any, Literal

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import (
    STANDARD_12_QUEUES,
    detect_special_day_notice,
    extract_intervals,
    html_to_lines,
    parse_uk_date,
)
from server.parsers.base import ParseError, SourceInfo, SourceParser

LIST_URL = "https://www.cherkasyoblenergo.com/api/v1/posts/main?lang=uk&limit=20"
DETAIL_URL_TEMPLATE = "https://www.cherkasyoblenergo.com/api/v1/posts/{slug}?lang=uk"

INFO = SourceInfo(
    source_id="cherkasy_oblenergo",
    region="cherkasy",
    provider="oblenergo-cherkasy",
    provider_name_uk="Черкасиобленерго",
    provider_name_en="Cherkasyoblenergo",
    url=LIST_URL,
    public_url="https://www.cherkasyoblenergo.com/vidkliuchennia?lang=uk",
    label_uk="Черкасиобленерго",
    label_en="Cherkasyoblenergo",
    poll_minutes=15,
)

_QUEUE_LINE_RE = re.compile(r"^\s*(?:підчерга|черга)?\s*([1-6]\.[12])\s*[:\-–—]?\s*(.+)$", re.IGNORECASE)
_SECOND_QUEUE_RE = re.compile(r"(?<!\d)[1-6]\.[12](?!\d)")
_SPACE_COLON_RE = re.compile(r"(\d{1,2})\s+:\s*(\d{2})")
_NO_OUTAGE_HINTS = (
    "не вимикається",
    "без відключень",
    "відключень не планується",
    "відключень немає",
    "не планується",
    "світло є",
)


@dataclass(frozen=True)
class _ParsedPost:
    day: date_type
    published_at: datetime | None
    is_update: bool
    queues: dict[str, list[tuple[int, int]]]
    source_url: str
    special: Literal["emergency", "gpv_cancelled"] | None = None


def _parse_iso_kyiv(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KYIV_TZ)
    return dt.astimezone(KYIV_TZ).replace(microsecond=0)


def _is_gpv_title(title: str) -> bool:
    lower = title.lower()
    if "обмеження потужності" in lower or "(гоп)" in lower:
        return False
    return (
        "гпв" in lower
        or "погодинних відключень" in lower
        or "аварійних відключень" in lower
        or "екстрені відключення" in lower
        or "(гав)" in lower
    )


def select_gpv_slugs(raw_list: bytes, *, max_posts: int = 6) -> list[str]:
    """Return slugs of recent household GPV posts from /api/v1/posts/main."""
    try:
        payload = json.loads(raw_list)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ParseError(f"{INFO.source_id}: post list is not JSON: {exc}") from exc

    items = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise ParseError(f"{INFO.source_id}: missing data list in posts/main response")

    slugs: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "")
        slug = str(item.get("slug") or "").strip()
        if slug and _is_gpv_title(title):
            slugs.append(slug)
            if len(slugs) >= max_posts:
                break
    return slugs


def _parse_post_object(post: dict[str, Any], fetched_at: datetime, source_id: str) -> _ParsedPost | None:
    title = str(post.get("title") or "").strip()
    if title and not _is_gpv_title(title):
        return None

    content = post.get("content")
    if not isinstance(content, str) or not content.strip():
        return None

    pub_at = _parse_iso_kyiv(post.get("publishedAt") or post.get("createdAt"))
    ref_date = (pub_at or fetched_at).astimezone(KYIV_TZ).date()
    lines = html_to_lines(content)
    if not lines:
        return None

    day = parse_uk_date(title, ref_date)
    if day is None:
        day = parse_uk_date(lines[0], ref_date)

    queues: dict[str, list[tuple[int, int]]] = {}
    for raw_line in lines:
        line = _SPACE_COLON_RE.sub(r"\1:\2", raw_line)
        match = _QUEUE_LINE_RE.match(line)
        if not match:
            continue
        queue = match.group(1)
        rest = match.group(2).strip()
        if _SECOND_QUEUE_RE.search(rest):
            raise ParseError(f"{source_id}: merged line with multiple queues starting at {queue}: {line!r}")
        lower = rest.lower()
        if ":" in rest:
            try:
                intervals = extract_intervals(rest)
            except ValueError as exc:
                raise ParseError(f"{source_id}: bad time interval for queue {queue}: {exc}") from exc
            if not intervals:
                raise ParseError(f"{source_id}: unparseable time text for queue {queue}: {rest!r}")
            queues[queue] = intervals
        elif any(hint in lower for hint in _NO_OUTAGE_HINTS):
            queues[queue] = []

    slug = str(post.get("slug") or "").strip()
    source_url = DETAIL_URL_TEMPLATE.format(slug=slug) if slug else INFO.url

    if not queues:
        notice = detect_special_day_notice(f"{title}\n" + "\n".join(lines))
        if notice is None:
            return None
        resolved_day = day or (pub_at.date() if pub_at else None)
        if resolved_day is None:
            return None
        return _ParsedPost(
            day=resolved_day,
            published_at=pub_at,
            is_update=True,
            queues={},
            source_url=source_url,
            special=notice,
        )

    if day is None:
        return None
    is_update = "оновлен" in title.lower() or "оновлен" in lines[0].lower()
    return _ParsedPost(day=day, published_at=pub_at, is_update=is_update, queues=queues, source_url=source_url)


def _merge_partial_update(
    base_intervals: list[tuple[int, int]],
    update_intervals: list[tuple[int, int]],
    cutoff_min: int,
) -> list[tuple[int, int]]:
    """Keep base schedule strictly before `cutoff_min` and apply update intervals from `cutoff_min` onward."""
    kept: list[tuple[int, int]] = []
    for start, end in base_intervals:
        if end <= cutoff_min:
            kept.append((start, end))
        elif start < cutoff_min:
            kept.append((start, cutoff_min))

    combined = sorted(kept + update_intervals)
    if not combined:
        return []
    merged: list[tuple[int, int]] = [combined[0]]
    for start, end in combined[1:]:
        p_start, p_end = merged[-1]
        if start <= p_end:
            merged[-1] = (p_start, max(p_end, end))
        else:
            merged.append((start, end))
    return merged


class CherkasyOblenergoParser(SourceParser):
    info = INFO

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError(f"{self.info.source_id}: response is not JSON: {exc}") from exc

        raw_posts: list[dict[str, Any]] = []
        if isinstance(payload, dict) and isinstance(payload.get("posts"), list):
            for entry in payload["posts"]:
                if isinstance(entry, dict):
                    raw_posts.append(entry["data"] if isinstance(entry.get("data"), dict) else entry)
        elif isinstance(payload, dict) and isinstance(payload.get("data"), dict):
            raw_posts.append(payload["data"])
        elif isinstance(payload, list):
            for entry in payload:
                if isinstance(entry, dict):
                    raw_posts.append(entry["data"] if isinstance(entry.get("data"), dict) else entry)
        else:
            raise ParseError(f"{self.info.source_id}: expected post detail or posts bundle JSON")

        parsed: list[_ParsedPost] = []
        for post in raw_posts:
            item = _parse_post_object(post, fetched_at, self.info.source_id)
            if item is not None:
                parsed.append(item)

        if not parsed:
            raise ParseError(f"{self.info.source_id}: no GPV posts parsed")

        by_day: dict[date_type, list[_ParsedPost]] = {}
        for item in parsed:
            by_day.setdefault(item.day, []).append(item)

        schedules: list[DaySchedule] = []
        for day in sorted(by_day):
            # Replay chronologically so partial updates and emergency/cancel notices apply in order.
            day_posts = sorted(
                by_day[day],
                key=lambda p: (
                    p.published_at or datetime.min.replace(tzinfo=KYIV_TZ),
                    1 if p.is_update else 0,
                ),
            )
            latest = day_posts[-1]
            if not latest.queues and latest.special == "emergency":
                schedules.extend(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.emergency,
                        slots=[],
                        source_url=latest.source_url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=latest.published_at,
                    )
                    for queue in STANDARD_12_QUEUES
                )
                continue
            if not latest.queues and latest.special == "gpv_cancelled":
                full_on = normalize_slots([], fill=SlotState.on)
                schedules.extend(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=full_on,
                        source_url=latest.source_url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=latest.published_at,
                    )
                    for queue in STANDARD_12_QUEUES
                )
                continue

            base_idx = next((i for i, p in enumerate(day_posts) if not p.is_update and len(p.queues) >= 6), None)
            if base_idx is None:
                continue

            base_post = day_posts[base_idx]
            merged_queues: dict[str, list[tuple[int, int]]] = {q: list(iv) for q, iv in base_post.queues.items()}
            latest_updated = base_post.published_at
            source_url = base_post.source_url

            for patch in day_posts[base_idx + 1 :]:
                if not patch.queues:
                    continue
                if patch.published_at and (latest_updated is None or patch.published_at > latest_updated):
                    latest_updated = patch.published_at
                source_url = patch.source_url

                if len(patch.queues) >= 12 and not patch.is_update:
                    merged_queues = {q: list(iv) for q, iv in patch.queues.items()}
                    continue

                # Partial update on the same day only describes remaining hours; keep earlier base hours.
                all_starts = [s for ivs in patch.queues.values() for s, _ in ivs]
                earliest_patch = min(all_starts) if all_starts else 0
                if patch.published_at and patch.published_at.date() == day:
                    pub_floor = patch.published_at.hour * 60
                    cutoff_min = min(pub_floor, earliest_patch)
                else:
                    cutoff_min = 0

                for queue, new_intervals in patch.queues.items():
                    base_iv = merged_queues.get(queue, [])
                    merged_queues[queue] = _merge_partial_update(base_iv, new_intervals, cutoff_min)

            for queue in sorted(merged_queues):
                raw_slots = [(s, e, SlotState.off) for s, e in merged_queues[queue]]
                slots = normalize_slots(raw_slots, fill=SlotState.on)
                schedules.append(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=slots,
                        source_url=source_url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=latest_updated,
                    )
                )

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no complete base schedule found")
        return schedules

    def follow_up_urls(self, responses: list[tuple[str, bytes]]) -> list[str]:
        if not responses:
            return []
        slugs = select_gpv_slugs(responses[0][1], max_posts=4)
        if not slugs:
            raise ParseError(f"{self.info.source_id}: no recent GPV posts found in posts/main list")
        return [DETAIL_URL_TEMPLATE.format(slug=slug) for slug in slugs]

    def parse_many(self, responses: list[tuple[str, bytes]], fetched_at: datetime) -> list[DaySchedule]:
        posts: list[dict[str, Any]] = []
        for _url, raw in responses:
            try:
                payload = json.loads(raw)
            except (ValueError, UnicodeDecodeError) as exc:
                raise ParseError(f"{self.info.source_id}: invalid JSON in response: {exc}") from exc
            if isinstance(payload, dict) and isinstance(payload.get("data"), list):
                # Initial posts/main list response; post bodies come from follow_up_urls().
                continue
            if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
                posts.append(payload["data"])
            elif isinstance(payload, dict) and isinstance(payload.get("posts"), list):
                for entry in payload["posts"]:
                    if isinstance(entry, dict):
                        posts.append(entry["data"] if isinstance(entry.get("data"), dict) else entry)
        if not posts:
            raise ParseError(f"{self.info.source_id}: no post detail payloads in responses")
        bundle = json.dumps({"posts": posts}, ensure_ascii=False).encode("utf-8")
        return self.parse(bundle, fetched_at)


parser = CherkasyOblenergoParser()
