"""Download the open-licensed fonts used by the synthetic text generators.

Fonts are stored in data/fonts/ (not in git). Every font here is SIL OFL 1.1 or Apache 2.0,
which allows rendering training images with it. These fonts are only used to make training
data; the app itself uses Onest (see prompts/02_ДИЗАЙН.md).

Usage: python -m synth.fonts   (from the ml/ folder)
"""
from __future__ import annotations

import io
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "data" / "fonts"

GF = "https://github.com/google/fonts/raw/main"

# name -> (url, license). Static TTFs where possible so PIL renders them without variation setup.
FONTS: dict[str, tuple[str, str]] = {
    "Roboto.ttf": (f"{GF}/ofl/roboto/Roboto%5Bwdth,wght%5D.ttf", "OFL-1.1"),
    "Inter.ttf": (f"{GF}/ofl/inter/Inter%5Bopsz,wght%5D.ttf", "OFL-1.1"),
    "NotoSans.ttf": (f"{GF}/ofl/notosans/NotoSans%5Bwdth,wght%5D.ttf", "OFL-1.1"),
    "OpenSans.ttf": (f"{GF}/ofl/opensans/OpenSans%5Bwdth,wght%5D.ttf", "OFL-1.1"),
    "SourceSans3.ttf": (f"{GF}/ofl/sourcesans3/SourceSans3%5Bwght%5D.ttf", "OFL-1.1"),
    "ShareTechMono.ttf": (f"{GF}/ofl/sharetechmono/ShareTechMono-Regular.ttf", "OFL-1.1"),
    "VT323.ttf": (f"{GF}/ofl/vt323/VT323-Regular.ttf", "OFL-1.1"),
    "Rubik.ttf": (f"{GF}/ofl/rubik/Rubik%5Bwght%5D.ttf", "OFL-1.1"),
    "IBMPlexSans.ttf": (f"{GF}/ofl/ibmplexsans/IBMPlexSans%5Bwdth,wght%5D.ttf", "OFL-1.1"),
    "Manrope.ttf": (f"{GF}/ofl/manrope/Manrope%5Bwght%5D.ttf", "OFL-1.1"),
    "Onest.ttf": (f"{GF}/ofl/onest/Onest%5Bwght%5D.ttf", "OFL-1.1"),
}

# DSEG (seven and fourteen segment fonts), SIL OFL 1.1, https://github.com/keshikan/DSEG
DSEG_ZIP = "https://github.com/keshikan/DSEG/releases/download/v0.46/fonts-DSEG_v046.zip"
DSEG_WANTED = [
    "DSEG7Classic-Bold.ttf", "DSEG7Classic-Regular.ttf", "DSEG7Classic-Italic.ttf",
    "DSEG7Modern-Bold.ttf", "DSEG7Modern-Regular.ttf", "DSEG7ClassicMini-Bold.ttf",
    "DSEG14Classic-Regular.ttf",
]

UA = "svitlo-planer-ml/0.1 (student hackathon project; font download)"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main() -> int:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    for name, (url, lic) in FONTS.items():
        dst = FONT_DIR / name
        if dst.exists() and dst.stat().st_size > 10_000:
            continue
        try:
            dst.write_bytes(_get(url))
            print(f"ok   {name} ({lic})")
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {name}: {e}", file=sys.stderr)
        time.sleep(2)
    if not all((FONT_DIR / n).exists() for n in DSEG_WANTED):
        try:
            z = zipfile.ZipFile(io.BytesIO(_get(DSEG_ZIP)))
            for info in z.infolist():
                base = info.filename.rsplit("/", 1)[-1]
                if base in DSEG_WANTED:
                    (FONT_DIR / base).write_bytes(z.read(info))
                    print(f"ok   {base} (OFL-1.1)")
        except Exception as e:  # noqa: BLE001
            print(f"FAIL DSEG: {e}", file=sys.stderr)
    have = sorted(p.name for p in FONT_DIR.glob("*.ttf"))
    print(f"{len(have)} fonts in {FONT_DIR}")
    return 0


def list_fonts(kind: str = "regular") -> list[Path]:
    """kind: 'regular' (UI-like sans), 'segment' (DSEG), 'lcd' (mono/pixel), 'all'."""
    files = sorted(FONT_DIR.glob("*.ttf"))
    seg = [p for p in files if p.name.startswith("DSEG")]
    lcd = [p for p in files if p.name in ("ShareTechMono.ttf", "VT323.ttf")]
    reg = [p for p in files if p not in seg and p not in lcd]
    return {"regular": reg, "segment": seg, "lcd": lcd, "all": files}[kind]


if __name__ == "__main__":
    raise SystemExit(main())
