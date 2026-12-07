from __future__ import annotations

import re
import string

import pytest

from server.i18n import LANGS, load

# Words that must not appear in anything the user sees (main brief, section 3).
FORBIDDEN = [
    r"\bai\b",
    r"\bии\b",
    r"\bші\b",
    r"штучн\w* інтелект",
    r"искусственн\w* интеллект",
    r"нейромереж",
    r"нейросет",
    r"\bgpt\b",
    r"claude",
    r"gemini",
    r"\bllm\b",
    r"\bml\b",
    r"машинн\w* навчан",
    r"розумн",
    r"\bsmart\b",
    r"магі",
    r"\bmagic",
    r"бот думає",
    r"упс",
]

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")


def _placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_languages_have_the_same_keys() -> None:
    keys = [set(load(lang)) for lang in LANGS]
    assert all(k == keys[0] for k in keys)


def test_placeholders_match_between_languages() -> None:
    base = load("uk")
    for lang in LANGS:
        for key, text in load(lang).items():
            assert _placeholders(text) == _placeholders(base[key]), f"{lang}:{key}"


@pytest.mark.parametrize("lang", LANGS)
def test_no_forbidden_words_emoji_or_shouting(lang: str) -> None:
    for key, text in load(lang).items():
        lowered = text.lower()
        for pattern in FORBIDDEN:
            assert not re.search(pattern, lowered), f"{lang}:{key} contains forbidden {pattern!r}"
        assert not EMOJI.search(text), f"{lang}:{key} contains an emoji or pictograph"
        assert "!" not in text, f"{lang}:{key} has '!' (no exclamation marks, 02_ДИЗАЙН.md section 8)"
        assert "\u2014" not in text, f"{lang}:{key} has em-dash (no em-dashes, anti-slop)"
        words = re.findall(r"[^\W\d_]{4,}", text)
        assert not any(word.isupper() for word in words), f"{lang}:{key} has a word in capitals"


def test_ukrainian_uses_straight_apostrophe_only() -> None:
    for key, text in load("uk").items():
        assert "\u2019" not in text and "`" not in text, key
