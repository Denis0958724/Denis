"""Shared text preprocessing, TF-IDF vectorization, and structural features for Model 4 (outage_text).

Used identically by:
- ml/text/train_outage_text.py (fitting vocab/IDF and training the classifier),
- ml/text/infer.py (both ONNXRuntime and pure-Python sparse runtime inference).

Pure Python stdlib (zero torch/sklearn dependency) so server/outage/ can run the exact trained
feature pipeline with zero train/serve skew.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

CLASSES: tuple[str, ...] = (
    "new_schedule",
    "schedule_change",
    "emergency_outage",
    "restoration",
    "offtopic",
)
CLASS_TO_IDX: dict[str, int] = {name: idx for idx, name in enumerate(CLASSES)}

_URL_RE = re.compile(r"https?://\S+|t\.me/\S+|www\.\S+", re.IGNORECASE)
_MENTION_RE = re.compile(r"@\w+")
_HASHTAG_RE = re.compile(r"#\w+")
_TIME_RE = re.compile(r"\b(?:[01]?\d|2[0-4])[:.][0-5]\d\b")
_RANGE_RE = re.compile(
    r"\b(?:[01]?\d|2[0-4])[:.][0-5]\d\s*(?:[-–—]|до|по)\s*(?:[01]?\d|2[0-4])[:.][0-5]\d\b",
    re.IGNORECASE,
)
_QUEUE_RE = re.compile(r"\b(?:[1-9]|[1-5]\d|60)\.[12]\b")
_DATE_RE = re.compile(r"\b\d{1,2}\.\d{2}(?:\.20\d{2})?\b")
_PHONE_EMAIL_RE = re.compile(r"<(?:PHONE|EMAIL|IBAN)>")
_WORD_RE = re.compile(r"\b\w+\b", re.UNICODE)

_UTILITY_RE = re.compile(
    r"\b(?:дтек|укренерго|yasno|ясно|цек|\w+обленерго|прикарпаттяобленерго|запоріжжяобленерго|"
    r"вінницяобленерго|хмельницькобленерго|черкасиобленерго|чернівціобленерго|миколаївобленерго|"
    r"полтаваобленерго|волиньобленерго|рівнеобленерго|харківобленерго|львівобленерго|"
    r"кіровоградобленерго|сумиобленерго|чернігівобленерго|житомиробленерго|тернопільобленерго|"
    r"закарпаттяобленерго)\w*\b",
    re.IGNORECASE | re.UNICODE,
)
_REGION_RE = re.compile(
    r"\b(?:вінниц|волин|дніпропетр|донец|житомир|закарпат|запоріз|запоріж|івано-франків|прикарпат|"
    r"київщ|київськ|кіровоград|кропивниц|луган|львів|миколаїв|одес|одещ|полтав|рівнен|сумськ|сумщин|"
    r"тернопіль|харків|херсон|хмельниц|хмельнич|черкас|черкащ|чернівец|буковин|чернігів)\w*\b",
    re.IGNORECASE | re.UNICODE,
)

# Domain-general Ukrainian structural indicators (provider-agnostic).
_RE_UPD = re.compile(
    r"\b(?:upd|оновлен\w*|змін[аиуо]\w*|додатков\w*|скоригован\w*|коригуван\w*|перенесен\w*|збільшен\w*|зменшен\w*)",
    re.IGNORECASE,
)
_RE_HEAD_UPD = re.compile(r"\b(?:upd|оновлен\w*|змін[аиуо]\w*|додатков\w*|скоригован\w*)", re.IGNORECASE)
_RE_EM = re.compile(
    r"(?:аварійн\w*\s+відключ|екстрен\w*\s+відключ|\bс?гав\b|графік\w*\s+(?:тимчасово\s+)?не\s+діють)",
    re.IGNORECASE,
)
_RE_HEAD_EM = re.compile(r"(?:аварійн\w*|екстрен\w*|\bс?гав\b|знеструмл\w*|атак\w*|обстріл\w*)", re.IGNORECASE)
_RE_DAMAGE_1 = re.compile(
    r"(?:знеструмлен\w*|без\s+світла|без\s+електропостачання)[^.\n]{0,120}"
    r"(?:обстріл|атак|удар|негод|пошкоджен|аварі|дрон|ракет)",
    re.IGNORECASE,
)
_RE_DAMAGE_2 = re.compile(
    r"(?:обстріл|атак|удар|негод|ворож|дрон|ракет)[^.\n]{0,120}"
    r"(?:знеструмлен|без\s+світла|без\s+електропостачання)",
    re.IGNORECASE,
)
_RE_REST = re.compile(
    r"(?:(?<!будуть\s)(?<!буде\s)(?:скасован[оіа]|відмінен[оіа])"
    r"|відмін\w*\s+(?:дії\s+)?(?:графік\w*\s+)?с?гав"
    r"|не\s+застосову\w*|не\s+запланован\w*|без\s+відключень"
    r"|відновлен\w*\s+(?:електропост|живлен)|повернули\s+світло|знову\s+зі\s+світлом)",
    re.IGNORECASE,
)
_RE_HEAD_REST = re.compile(
    r"(?:скасован|відмін|повернули\s+світло|знову\s+зі\s+світлом|відновлен|не\s+застосову|без\s+відключень)",
    re.IGNORECASE,
)
_RE_FUTURE_CANCEL = re.compile(r"(?:будуть\s+скасован|буде\s+скасован)", re.IGNORECASE)
_RE_SUMMARY = re.compile(
    r"(?:підсумк\w*|минулого\s+тижня|за\s+тиждень|за\s+місяць|за\s+рік|\d+(?:[.,]\d+)?\s+млн\s+(?:родин|осель))",
    re.IGNORECASE,
)
_RE_GPV = re.compile(r"(?:графік\w*\s+погодинних\s+відключень|\bгпв\b|графік\w*\s+заживлення)", re.IGNORECASE)
_RE_GOP = re.compile(
    r"(?:графік\w*\s+обмеження\s+(?:споживання\s+)?(?:електричної\s+)?потужності|\bгоп\b)",
    re.IGNORECASE,
)
_RE_REPAIR = re.compile(
    r"(?:планов\w*\s+роб|ремонтн\w*\s+роб|технічн\w*\s+обслуговуван|профілактичн\w*\s+роб)",
    re.IGNORECASE,
)
_RE_OFFTOPIC_KW = re.compile(
    r"(?:тариф\w*|оплат\w*|показ\w*\s+лічильник|ваканс\w*|вітаємо|шахра\w*|особов\w*\s+рахун|чат-бот)",
    re.IGNORECASE,
)
_RE_FAQ = re.compile(r"^\s*[«\"']?(?:чому\b|що\s+робити\b|як\s+дізнатися\b|нагадування\s+щодо\b)", re.IGNORECASE)
_RE_QUEUE_WORD = re.compile(r"\b(?:підчерг|черг|груп)\w*\b", re.IGNORECASE)
_RE_CANCEL_QUEUE = re.compile(
    r"(?:скасован\w*|не\s+застосову\w*)\s+(?:\S+\s+){0,4}(?:для|у|в)?\s*"
    r"(?:\d+(?:\.\d)?\s*(?:під)?черг|(?:під)?черг\w*\s+\d)",
    re.IGNORECASE,
)

SCALAR_FEATURE_COUNT = 23


def normalize_text(text: str, *, mask_providers: bool = False) -> str:
    cleaned = text.replace("\xa0", " ").replace("’", "'").replace("ʼ", "'").replace("`", "'")
    cleaned = _URL_RE.sub(" __url__ ", cleaned)
    cleaned = _MENTION_RE.sub(" __mention__ ", cleaned)
    cleaned = _HASHTAG_RE.sub(" ", cleaned)
    cleaned = _PHONE_EMAIL_RE.sub(" __contact__ ", cleaned)
    if mask_providers:
        cleaned = _UTILITY_RE.sub(" __utility__ ", cleaned)
        cleaned = _REGION_RE.sub(" __region__ ", cleaned)
    cleaned = _TIME_RE.sub(" __time__ ", cleaned)
    cleaned = _QUEUE_RE.sub(" __queue__ ", cleaned)
    cleaned = _DATE_RE.sub(" __date__ ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def extract_head(text: str, *, mask_providers: bool = False) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    head = lines[0] if lines else text[:160]
    if len(head) < 40 and len(lines) > 1:
        head = f"{head} {lines[1]}"
    return normalize_text(head[:220], mask_providers=mask_providers)


def extract_scalar_features(raw: str) -> list[float]:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    head = (lines[0] if lines else raw[:160])[:220]
    n_ranges = len(_RANGE_RE.findall(raw))
    n_times = len(_TIME_RE.findall(raw))
    n_queues = len(set(_QUEUE_RE.findall(raw)))
    n_lines = len(lines)
    n_chars = len(raw)

    has_rest = 1.0 if _RE_REST.search(raw) else 0.0
    head_rest = 1.0 if _RE_HEAD_REST.search(head) else 0.0
    has_em = 1.0 if (_RE_EM.search(raw) and not head_rest) else 0.0
    head_em = 1.0 if (_RE_HEAD_EM.search(head) and not head_rest) else 0.0

    return [
        math.log1p(n_ranges) / 4.0,
        math.log1p(n_times) / 4.0,
        math.log1p(n_queues) / 3.0,
        math.log1p(n_lines) / 4.0,
        math.log1p(n_chars) / 8.0,
        1.0 if n_queues >= 4 else 0.0,
        1.0 if n_ranges >= 3 else 0.0,
        1.0 if _RE_UPD.search(raw) else 0.0,
        1.0 if _RE_HEAD_UPD.search(head) else 0.0,
        has_em,
        head_em,
        1.0 if (_RE_DAMAGE_1.search(raw) or _RE_DAMAGE_2.search(raw)) else 0.0,
        has_rest,
        head_rest,
        1.0 if _RE_FUTURE_CANCEL.search(raw) else 0.0,
        1.0 if _RE_SUMMARY.search(raw) else 0.0,
        1.0 if _RE_GPV.search(raw) else 0.0,
        1.0 if _RE_GOP.search(raw) else 0.0,
        1.0 if _RE_REPAIR.search(raw) else 0.0,
        1.0 if _RE_OFFTOPIC_KW.search(raw) else 0.0,
        1.0 if _RE_FAQ.search(head) else 0.0,
        1.0 if _RE_QUEUE_WORD.search(raw) else 0.0,
        1.0 if _RE_CANCEL_QUEUE.search(raw) else 0.0,
    ]


def word_ngrams(text: str, min_n: int = 1, max_n: int = 2) -> list[str]:
    tokens = _WORD_RE.findall(text)
    out: list[str] = []
    if min_n <= 1 <= max_n:
        out.extend(tokens)
    for n in range(max(2, min_n), max_n + 1):
        for i in range(len(tokens) - n + 1):
            out.append(" ".join(tokens[i : i + n]))
    return out


def char_wb_ngrams(text: str, min_n: int = 3, max_n: int = 5) -> list[str]:
    """Match scikit-learn's analyzer='char_wb' exactly."""
    out: list[str] = []
    for word in text.split():
        padded = f" {word} "
        length = len(padded)
        for n in range(min_n, min(max_n, length) + 1):
            for i in range(length - n + 1):
                out.append(padded[i : i + n])
    return out


@dataclass(frozen=True)
class TfidfBlock:
    vocab: dict[str, int]
    idf: list[float]
    weight: float
    analyzer: str  # "word" | "char_wb"
    min_n: int
    max_n: int

    def vectorize_sparse(self, text: str, offset: int) -> list[tuple[int, float]]:
        grams = (
            word_ngrams(text, self.min_n, self.max_n)
            if self.analyzer == "word"
            else char_wb_ngrams(text, self.min_n, self.max_n)
        )
        counts: Counter[int] = Counter()
        vocab = self.vocab
        for g in grams:
            idx = vocab.get(g)
            if idx is not None:
                counts[idx] += 1
        if not counts:
            return []
        idf = self.idf
        raw_vals = [(idx, (1.0 + math.log(tf)) * idf[idx]) for idx, tf in counts.items()]
        norm = math.sqrt(sum(v * v for _, v in raw_vals))
        if norm <= 0.0:
            return []
        scale = self.weight / norm
        return [(offset + idx, v * scale) for idx, v in raw_vals]


@dataclass(frozen=True)
class FeatureSpec:
    word_block: TfidfBlock
    char_block: TfidfBlock
    head_block: TfidfBlock
    scalar_weight: float
    mask_providers: bool

    @property
    def num_features(self) -> int:
        return (
            len(self.word_block.idf)
            + len(self.char_block.idf)
            + len(self.head_block.idf)
            + SCALAR_FEATURE_COUNT
        )

    def vectorize_sparse(self, raw_text: str) -> list[tuple[int, float]]:
        body = normalize_text(raw_text, mask_providers=self.mask_providers)
        head = extract_head(raw_text, mask_providers=self.mask_providers)
        off_c = len(self.word_block.idf)
        off_h = off_c + len(self.char_block.idf)
        off_s = off_h + len(self.head_block.idf)

        out = self.word_block.vectorize_sparse(body, 0)
        out.extend(self.char_block.vectorize_sparse(body, off_c))
        out.extend(self.head_block.vectorize_sparse(head, off_h))
        scalars = extract_scalar_features(raw_text)
        sw = self.scalar_weight
        for i, val in enumerate(scalars):
            if val != 0.0:
                out.append((off_s + i, val * sw))
        return out

    def to_dict(self) -> dict:
        return {
            "mask_providers": self.mask_providers,
            "scalar_weight": self.scalar_weight,
            "word_block": {
                "vocab": self.word_block.vocab,
                "idf": [round(x, 6) for x in self.word_block.idf],
                "weight": self.word_block.weight,
                "analyzer": self.word_block.analyzer,
                "min_n": self.word_block.min_n,
                "max_n": self.word_block.max_n,
            },
            "char_block": {
                "vocab": self.char_block.vocab,
                "idf": [round(x, 6) for x in self.char_block.idf],
                "weight": self.char_block.weight,
                "analyzer": self.char_block.analyzer,
                "min_n": self.char_block.min_n,
                "max_n": self.char_block.max_n,
            },
            "head_block": {
                "vocab": self.head_block.vocab,
                "idf": [round(x, 6) for x in self.head_block.idf],
                "weight": self.head_block.weight,
                "analyzer": self.head_block.analyzer,
                "min_n": self.head_block.min_n,
                "max_n": self.head_block.max_n,
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> FeatureSpec:
        def _blk(raw: dict) -> TfidfBlock:
            return TfidfBlock(
                vocab={str(k): int(v) for k, v in raw["vocab"].items()},
                idf=[float(x) for x in raw["idf"]],
                weight=float(raw["weight"]),
                analyzer=str(raw["analyzer"]),
                min_n=int(raw["min_n"]),
                max_n=int(raw["max_n"]),
            )

        return cls(
            word_block=_blk(data["word_block"]),
            char_block=_blk(data["char_block"]),
            head_block=_blk(data["head_block"]),
            scalar_weight=float(data["scalar_weight"]),
            mask_providers=bool(data["mask_providers"]),
        )
