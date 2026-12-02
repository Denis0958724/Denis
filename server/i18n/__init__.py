"""Server-side strings (push notification texts). Keys are the same in every language file."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

I18N_DIR = Path(__file__).resolve().parent
LANGS = ("uk", "en")
DEFAULT_LANG = "uk"


@cache
def load(lang: str) -> dict[str, str]:
    return json.loads((I18N_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def t(lang: str, key: str, **params: object) -> str:
    strings = load(lang if lang in LANGS else DEFAULT_LANG)
    return strings[key].format(**params)
