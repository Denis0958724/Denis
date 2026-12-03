"""Official Telegram web-preview reader (t.me/s/<channel>) and rule-based outage classifier.

All text fetched from public channels is untrusted data, never executable instructions.
Network access goes exclusively through server.http_client.PoliteFetcher (robots.txt,
>= 5s per-host interval, ETag/Last-Modified caching), plus a per-channel TTL cache here.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from typing import Protocol

from server.config import KYIV_TZ
from server.http_client import PoliteFetcher, SourceBlocked
from server.outage.models import TextClassification, TextEntities, TextMessageType
from server.outage.reports import ChannelSignal, OutageStore

logger = logging.getLogger(__name__)

TELEGRAM_PUBLIC_URL = "https://t.me/s/{channel}"


@dataclass(frozen=True)
class OfficialChannel:
    channel: str
    region: str | None  # None means nationwide / multi-region (e.g. Ukrenergo, DTEK group)
    provider: str
    name_uk: str
    name_en: str
    proof_url: str


# Official channels verified via utility websites (see ml/datasets/outage_text/channels.json).
OFFICIAL_CHANNELS: tuple[OfficialChannel, ...] = (
    OfficialChannel(
        channel="Ukrenergo",
        region=None,
        provider="ukrenergo",
        name_uk="НЕК Укренерго",
        name_en="NPC Ukrenergo",
        proof_url="https://ua.energy/",
    ),
    OfficialChannel(
        channel="dtek_ua",
        region=None,
        provider="dtek",
        name_uk="ДТЕК",
        name_en="DTEK",
        proof_url="https://grids.dtek.com/",
    ),
    OfficialChannel(
        channel="Zaporizhzhyaoblenergo_news",
        region="zaporizhzhia",
        provider="oblenergo-zaporizhzhia",
        name_uk="Запоріжжяобленерго",
        name_en="Zaporizhzhiaoblenergo",
        proof_url="https://www.zoe.com.ua/",
    ),
    OfficialChannel(
        channel="mk_energy_ua",
        region="mykolaiv",
        provider="oblenergo-mykolaiv",
        name_uk="Миколаївобленерго",
        name_en="Mykolaivoblenergo",
        proof_url="https://www.energy.mk.ua/",
    ),
    OfficialChannel(
        channel="pat_cherkasyoblenergo",
        region="cherkasy",
        provider="oblenergo-cherkasy",
        name_uk="Черкасиобленерго",
        name_en="Cherkasyoblenergo",
        proof_url="https://www.cherkasyoblenergo.com/",
    ),
    OfficialChannel(
        channel="oe_cv_ua",
        region="chernivtsi",
        provider="oblenergo-chernivtsi",
        name_uk="Чернівціобленерго",
        name_en="Chernivtsioblenergo",
        proof_url="https://oblenergo.cv.ua/",
    ),
    OfficialChannel(
        channel="SvitloKropyvnytskyiMisto",
        region="kirovohrad",
        provider="oblenergo-kirovohrad",
        name_uk="Кіровоградобленерго",
        name_en="Kirovohradoblenergo",
        proof_url="https://kiroe.com.ua/",
    ),
)

CHANNELS_BY_NAME: dict[str, OfficialChannel] = {c.channel.lower(): c for c in OFFICIAL_CHANNELS}


@dataclass(frozen=True)
class ChannelPost:
    channel: str
    post_id: str
    published_at: datetime
    text: str
    url: str


class _TelegramPreviewParser(HTMLParser):
    """Parse public t.me/s/<channel> HTML into raw post records without external libraries."""

    def __init__(self, channel: str) -> None:
        super().__init__(convert_charrefs=True)
        self._channel = channel
        self.posts: list[ChannelPost] = []

        self._msg_depth = 0
        self._post_id: str | None = None
        self._post_url: str | None = None
        self._post_time: datetime | None = None
        self._text_chunks: list[str] = []

        self._in_text = False
        self._text_depth = 0
        self._skip_emoji_depth = 0

    def _classes(self, attrs: list[tuple[str, str | None]]) -> set[str]:
        for name, val in attrs:
            if name == "class" and val:
                return set(val.split())
        return set()

    def _attr(self, attrs: list[tuple[str, str | None]], target: str) -> str | None:
        for name, val in attrs:
            if name == target:
                return val
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        classes = self._classes(attrs)

        if lower == "div":
            data_post = self._attr(attrs, "data-post")
            if self._msg_depth == 0 and data_post and "tgme_widget_message" in classes:
                self._msg_depth = 1
                self._post_id = data_post.split("/")[-1]
                self._post_url = f"https://t.me/{data_post}"
                self._post_time = None
                self._text_chunks = []
                return

            if self._msg_depth > 0:
                self._msg_depth += 1
                if not self._in_text and "tgme_widget_message_text" in classes:
                    self._in_text = True
                    self._text_depth = 1
                elif self._in_text:
                    self._text_depth += 1
            return

        if self._msg_depth == 0:
            return

        if lower == "time" and self._post_time is None:
            dt_raw = self._attr(attrs, "datetime")
            if dt_raw:
                try:
                    dt = datetime.fromisoformat(dt_raw.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=KYIV_TZ)
                    self._post_time = dt.astimezone(KYIV_TZ).replace(microsecond=0)
                except ValueError:
                    pass
        elif self._in_text:
            if lower == "br":
                self._text_chunks.append("\n")
            elif lower == "i" and "emoji" in classes:
                self._skip_emoji_depth += 1

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if self._in_text and lower == "i" and self._skip_emoji_depth > 0:
            self._skip_emoji_depth -= 1
            return

        if lower == "div" and self._msg_depth > 0:
            if self._in_text:
                self._text_depth -= 1
                if self._text_depth == 0:
                    self._in_text = False
            self._msg_depth -= 1
            if self._msg_depth == 0:
                self._flush_post()

    def handle_data(self, data: str) -> None:
        if self._in_text and self._skip_emoji_depth == 0:
            self._text_chunks.append(data)

    def _flush_post(self) -> None:
        if self._post_id and self._post_time is not None:
            raw_text = "".join(self._text_chunks).replace("\xa0", " ")
            lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw_text.splitlines()]
            cleaned = "\n".join(line for line in lines if line)
            if cleaned:
                self.posts.append(
                    ChannelPost(
                        channel=self._channel,
                        post_id=self._post_id,
                        published_at=self._post_time,
                        text=cleaned,
                        url=self._post_url or f"https://t.me/{self._channel}/{self._post_id}",
                    )
                )
        self._post_id = None
        self._post_url = None
        self._post_time = None
        self._text_chunks = []
        self._in_text = False
        self._text_depth = 0
        self._skip_emoji_depth = 0


def parse_telegram_channel_html(channel: str, raw: bytes) -> list[ChannelPost]:
    """Extract posts from a public https://t.me/s/<channel> page."""
    parser = _TelegramPreviewParser(channel)
    parser.feed(raw.decode("utf-8", errors="replace"))
    parser.close()
    return parser.posts


class OutageTextClassifier(Protocol):
    """Classifier interface matching docs/CONTRACTS.md section 5 (`outage_text`)."""

    def classify(self, text: str, *, default_region: str | None = None) -> TextClassification: ...


# Keyword stems mapping Ukrainian regional mentions to server/regions.py IDs.
_REGION_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("kyiv-oblast", ("київщин", "київській обл", "київська обл", "бучанськ", "вишгородськ", "броварськ")),
    ("kyiv-city", ("у києві", "в києві", "м. київ", "київ:")),
    ("dnipropetrovsk", ("дніпропетров", "дніпрі", "кривому розі", "кривий ріг")),
    ("odesa", ("одещин", "одеськ", "в одесі", "у одесі")),
    ("lviv", ("львівщин", "львівськ", "у львові", "в львові")),
    ("kharkiv", ("харківщин", "харківськ", "у харкові", "в харкові")),
    ("zaporizhzhia", ("запорізьк", "запоріжж")),
    ("mykolaiv", ("миколаївщин", "миколаївськ", "у миколаєві")),
    ("poltava", ("полтавщин", "полтавськ")),
    ("rivne", ("рівненщин", "рівненськ")),
    ("chernivtsi", ("буковин", "чернівецьк")),
    ("cherkasy", ("черкащин", "черкаськ")),
    ("kirovohrad", ("кіровоград", "кропивницьк")),
    ("sumy", ("сумщин", "сумськ")),
    ("volyn", ("волинськ", "на волині")),
    ("khmelnytskyi", ("хмельниччин", "хмельницьк")),
    ("zhytomyr", ("житомирщин", "житомирськ")),
    ("ternopil", ("тернопільщин", "тернопільськ")),
    ("ivano-frankivsk", ("прикарпатт", "івано-франків")),
    ("zakarpattia", ("закарпатт", "закарпатськ")),
    ("chernihiv", ("чернігівщин", "чернігівськ")),
    ("vinnytsia", ("вінниччин", "вінницьк")),
)

_FAQ_OR_SUMMARY_RE = re.compile(
    r"(?:^\s*[«\"']?(?:чому\b|що\s+робити\b|нагадування\s+щодо\b|відповідаємо\s+на\s+запитання\b"
    r"|світло\s+повернул\w*[?\s–—-])"
    r"|\bпідсумки\s+(?:тижня|місяця|січня|лютого|березня|квітня|травня|червня|липня|серпня|вересня|жовтня|листопада|грудня)\b)",
    re.IGNORECASE,
)
_RESTORATION_RE = re.compile(
    r"(?:(?<!будуть\s)(?<!буде\s)(?:скасован[оіа]|відмінен[оіа]|відмін\w*\s+(?:дії\s+)?(?:графік\w*\s+)?)\s*"
    r"(?:спеціальн\w*\s+)?(?:графік\w*\s+аварійн\w*|(?<![\w])с?гав(?![\w])|екстрен\w*\s+відключ\w*|аварійн\w*\s+відключ\w*)"
    r"|(?:графік\w*\s+аварійн\w*|(?<![\w])с?гав(?![\w])|екстрен\w*\s+відключ\w*|аварійн\w*\s+відключ\w*)"
    r"(?:\d\.\d|[^.\n]){0,60}(?<!будуть\s)(?<!буде\s)(?:скасован[оіа]|відмінен[оіа])"
    r"|поверта\w*\s+до\s+графік"
    r"|електропостачання\s+відновлен[оіа])",
    re.IGNORECASE,
)
_EMERGENCY_RE = re.compile(
    r"(?:"
    r"(?<!можуть\sбути\s)(?<!може\sбути\s)(?<!чи\s)"
    r"(?:застосован[оіа]|запроваджен[оіа]|введен[оіа]|діють)\s+"
    r"(?:спеціальн\w*\s+)?(?:графік\w*\s+аварійн\w*\s+відключень|аварійн\w*\s+(?:відключ\w*|знеструмл\w*)"
    r"|екстрен\w*\s+(?:відключ\w*|знеструмл\w*)|(?<![\w])с?гав(?![\w]))"
    r"|(?:аварійн\w*\s+відключ\w*|екстрен\w*\s+відключ\w*)\s+(?:діють|застосован[оіа]|запроваджен[оіа])"
    r"|(?<!під\sчас\sаварійних\sвідключень\s)(?<!під\sчас\sекстрених\sвідключень\s)"
    r"графік\w*(?:\s+погодинних\s+відключень)?\s+(?:тимчасово\s+)?(?:не\s+діють|не\s+працюють)"
    r")",
    re.IGNORECASE,
)
_CHANGE_RE = re.compile(
    r"(?:оновлен\w*\s+(?:гпв|графік)|змін\w*\s+(?:у\s+)?графік|графік\w*\s+змінен)",
    re.IGNORECASE,
)
_SCHEDULE_RE = re.compile(r"(?:графік\w*\s+погодинних\s+відключень|\bгпв\b)", re.IGNORECASE)
_QUEUE_RE = re.compile(r"\b(?:[1-9]|[1-5]\d|60)\.[12]\b")
_TIME_PAIR_RE = re.compile(r"\b([01]?\d|2[0-4]):([0-5]\d)\b")


class RuleBasedOutageClassifier:
    """Deterministic fallback classifier until the trained T-027 model is plugged in."""

    def classify(self, text: str, *, default_region: str | None = None) -> TextClassification:
        lower = text.lower()
        region = default_region
        if region is None:
            for slug, stems in _REGION_KEYWORDS:
                if any(stem in lower for stem in stems):
                    region = slug
                    break

        queues = sorted(set(_QUEUE_RE.findall(text)))
        times = [f"{int(h):02d}:{m}" for h, m in _TIME_PAIR_RE.findall(text)]
        start = times[0] if len(times) >= 1 else None
        end = times[1] if len(times) >= 2 else None

        msg_type: TextMessageType = "offtopic"
        confidence = 0.65

        if _FAQ_OR_SUMMARY_RE.search(text):
            msg_type = "offtopic"
            confidence = 0.70
        elif _RESTORATION_RE.search(text):
            msg_type = "restoration"
            confidence = 0.85
        elif _EMERGENCY_RE.search(text):
            msg_type = "emergency_outage"
            confidence = 0.85
        elif _CHANGE_RE.search(text):
            msg_type = "schedule_change"
            confidence = 0.78
        elif _SCHEDULE_RE.search(text):
            msg_type = "new_schedule"
            confidence = 0.75

        return TextClassification(
            type=msg_type,
            entities=TextEntities(region=region, places=[], queues=queues, start=start, end=end),
            confidence=confidence,
        )


class ModelOutageClassifier:
    """Adapter wrapping the trained Model 4 (ml/text/infer.py, ONNX or pure-Python sparse backend)."""

    def __init__(self, model: object) -> None:
        self._model = model

    @classmethod
    def load(cls, models_dir: str | None = None) -> ModelOutageClassifier:
        from ml.text.infer import DEFAULT_MODELS_DIR, OutageTextModel

        target = DEFAULT_MODELS_DIR if models_dir is None else models_dir
        return cls(OutageTextModel.load(target))

    def classify(self, text: str, *, default_region: str | None = None) -> TextClassification:
        raw = self._model.classify(text, default_region=default_region)  # type: ignore[attr-defined]
        return TextClassification(
            type=raw["type"],
            entities=TextEntities(**raw["entities"]),
            confidence=float(raw["confidence"]),
        )


def load_default_classifier() -> OutageTextClassifier:
    """Load trained Model 4 when artifacts are present; otherwise fall back to RuleBasedOutageClassifier."""
    try:
        return ModelOutageClassifier.load()
    except Exception as exc:
        logger.info("outage_text model unavailable (%s), using RuleBasedOutageClassifier", type(exc).__name__)
        return RuleBasedOutageClassifier()


class ChannelMonitor:
    """Polite cached reader of official t.me/s/ channels that persists outage signals."""

    def __init__(
        self,
        fetcher: PoliteFetcher,
        store: OutageStore,
        *,
        classifier: OutageTextClassifier | None = None,
        channels: tuple[OfficialChannel, ...] = OFFICIAL_CHANNELS,
        cache_ttl_seconds: float = 300.0,
    ) -> None:
        self._fetcher = fetcher
        self._store = store
        self._classifier = classifier or load_default_classifier()
        self._channels = channels
        self._cache_ttl = max(60.0, float(cache_ttl_seconds))
        self._last_polled: dict[str, float] = {}

    def ingest_html(self, channel_info: OfficialChannel, raw: bytes) -> list[ChannelSignal]:
        """Pure-ish ingestion from raw HTML bytes (used by poll and by offline tests)."""
        posts = parse_telegram_channel_html(channel_info.channel, raw)
        stored: list[ChannelSignal] = []
        for post in posts:
            result = self._classifier.classify(post.text, default_region=channel_info.region)
            if result.type == "offtopic":
                continue
            signal = ChannelSignal(
                channel=channel_info.channel,
                post_id=post.post_id,
                region=result.entities.region,
                queues=tuple(result.entities.queues),
                signal_type=result.type,
                published_at=post.published_at,
                url=post.url,
                label_uk=channel_info.name_uk,
                label_en=channel_info.name_en,
                confidence=result.confidence,
            )
            if self._store.save_channel_signal(signal):
                stored.append(signal)
        return stored

    async def poll_channel(self, channel_info: OfficialChannel, *, force: bool = False) -> list[ChannelSignal]:
        now_mono = time.monotonic()
        last = self._last_polled.get(channel_info.channel)
        if not force and last is not None and (now_mono - last) < self._cache_ttl:
            return []

        url = TELEGRAM_PUBLIC_URL.format(channel=channel_info.channel)
        try:
            fetched = await self._fetcher.get(url)
        except SourceBlocked as exc:
            logger.warning("outage channel %s blocked: %s", channel_info.channel, exc)
            self._last_polled[channel_info.channel] = now_mono
            return []
        except Exception as exc:
            logger.warning("outage channel %s fetch failed: %s", channel_info.channel, type(exc).__name__)
            return []

        self._last_polled[channel_info.channel] = now_mono
        return self.ingest_html(channel_info, fetched.content)

    async def poll_all(self, *, force: bool = False) -> int:
        added = 0
        for channel_info in self._channels:
            added += len(await self.poll_channel(channel_info, force=force))
        return added
