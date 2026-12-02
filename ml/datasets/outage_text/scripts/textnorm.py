"""Text normalisation for D4 posts: emoji removal and privacy masking (stdlib only).

- Emoji and pictographs are removed (project rule: no emoji in any file). Keycap digits keep
  their digit ("1" + U+FE0F + U+20E3 becomes "1"), so numbered queue lists stay readable.
- Phone numbers become <PHONE>, e-mail addresses become <EMAIL>.
"""

from __future__ import annotations

import re

# Code point ranges treated as emoji / pictographs.
_EMOJI_RANGES = [
    (0x1F000, 0x1FAFF),  # mahjong, cards, enclosed alnum suppl., pictographs, emoticons, transport, flags
    (0x2600, 0x27BF),    # misc symbols, dingbats
    (0x2B00, 0x2BFF),    # arrows and symbols (stars, circles, squares used as emoji)
    (0x231A, 0x231B), (0x2328, 0x2328), (0x23CF, 0x23CF), (0x23E9, 0x23FA),
    (0x25AA, 0x25AB), (0x25B6, 0x25B6), (0x25C0, 0x25C0), (0x25FB, 0x25FE),
    (0x2934, 0x2935), (0x203C, 0x203C), (0x2049, 0x2049), (0x2139, 0x2139), (0x24C2, 0x24C2),
    (0x3030, 0x3030), (0x303D, 0x303D), (0x3297, 0x3297), (0x3299, 0x3299),
    (0xFE00, 0xFE0F),    # variation selectors
    (0x200D, 0x200D),    # zero width joiner
    (0x20E3, 0x20E3),    # combining keycap
    (0xE0020, 0xE007F),  # tag characters
]
_EMOJI_CLASS = "".join(
    (re.escape(chr(a)) if a == b else f"{re.escape(chr(a))}-{re.escape(chr(b))}") for a, b in _EMOJI_RANGES
)
EMOJI_RE = re.compile(f"[{_EMOJI_CLASS}]+")

EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w-])")
# Candidate: starts with +, ( or a digit, digits with spaces / dashes / brackets in between.
_PHONE_CAND_RE = re.compile(r"(?<![\w.:/+\-])(\+?\(?\d[\d \t\u00a0\-()]{7,20}\d)(?![\w/]|[.:,\-]\d)")


IBAN_RE = re.compile(r"(?<![A-Za-z0-9])UA\d{27}(?!\d)")
MULTI_PHONE_RE = re.compile(r"(?:\+?38\s*)?\(0\d{2}(?:\s*/\s*0\d{2})+\)\s*\d{3}[\s-]?\d{2}[\s-]?\d{2}")
MASK_COUNTS = {"iban": 0}


def strip_emoji(text: str) -> tuple[str, int]:
    count = 0

    def repl(m: re.Match) -> str:
        nonlocal count
        chunk = m.group(0)
        # Only variation selectors / keycap / ZWJ: drop silently (keycap digits keep the digit).
        if all(ord(c) in (0xFE0F, 0xFE0E, 0x20E3, 0x200D) for c in chunk):
            return ""
        count += 1
        return " "

    out = EMOJI_RE.sub(repl, text)
    # Tidy spaces left behind, but keep line structure.
    out = re.sub(r"[ \t\u00a0]{2,}", " ", out)
    out = "\n".join(line.strip() for line in out.split("\n"))
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    return out, count


def _is_phone(candidate: str) -> bool:
    digits = re.sub(r"\D", "", candidate)
    if not 9 <= len(digits) <= 12:
        return False
    compact = candidate.replace(" ", "").replace("\u00a0", "").replace("\t", "")
    # Ukrainian numbers: +380..., 380..., 0XX..., (0XX)...
    if not re.match(r"^(\+?38)?\(?0", compact):
        return False
    # A plain run of 9-12 digits without separators that does not start with 0 or +38 is not a phone.
    return True


def mask_private(text: str) -> tuple[str, int, int]:
    """Return (text, n_phone, n_email)."""
    text, n_email = EMAIL_RE.subn("<EMAIL>", text)
    # Cloudflare e-mail obfuscation leaves this placeholder in the page text.
    text, n_cf = re.subn(r"\[email\s*protected\]", "<EMAIL>", text)
    n_email += n_cf
    # Bank account numbers (IBAN, company payment details on some news pages).
    text, n_iban = IBAN_RE.subn("<IBAN>", text)
    MASK_COUNTS["iban"] += n_iban
    # Several operator prefixes for one number: +38 (056/066/067) 790-99-00.
    text, n_phone = MULTI_PHONE_RE.subn("<PHONE>", text)

    def repl(m: re.Match) -> str:
        nonlocal n_phone
        cand = m.group(1)
        if _is_phone(cand):
            n_phone += 1
            return "<PHONE>"
        return cand

    text = _PHONE_CAND_RE.sub(repl, text)
    return text, n_phone, n_email


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    samples = [
        "Телефон: +38 (044) 123-45-67, гаряча лінія 0 800 30 95 95.",
        "Пишіть на info@example.com або 0332 77 22 35",
        "З 08:00 до 12:00, 01.12.2026, черга 3.1, 380 000 абонентів, 1 500 000 грн",
        "Номер (067) 123 45 67 і 15-26 і 2026-12-01",
        "1" + chr(0xFE0F) + chr(0x20E3) + " черга: 08:00-12:00 " + chr(0x26A1) + chr(0xFE0F) + " Увага " + chr(0x1F534),
    ]
    for s in samples:
        t, e = strip_emoji(s)
        t, p, m = mask_private(t)
        print(repr(t), e, p, m)
