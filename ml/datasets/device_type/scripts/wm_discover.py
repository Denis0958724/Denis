"""Explore Wikimedia Commons categories (helper for building commons_categories.json).

Usage (from project root):
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_discover.py search "power bank" "power banks"
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_discover.py subcats "Power banks"
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_discover.py files "Power banks" --limit 40

All API responses are cached (data/_cache/commons/api/), 3 s between network requests.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wm_api import Client  # noqa: E402


def cat_title(name: str) -> str:
    name = name.strip()
    return name if name.startswith("Category:") else "Category:" + name


def show_cats(pages: list[dict]) -> None:
    for p in pages:
        ci = p.get("categoryinfo", {})
        print(f"  {p['title'][9:]:<70} files={ci.get('files', 0):>5} subcats={ci.get('subcats', 0):>4}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["search", "subcats", "files"])
    ap.add_argument("terms", nargs="+")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--delay", type=float, default=3.0)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    c = Client(delay=a.delay)
    for t in a.terms:
        if a.mode == "search":
            print(f"search: {t}")
            d = c.api({"generator": "search", "gsrsearch": t, "gsrnamespace": "14",
                       "gsrlimit": str(a.limit), "prop": "categoryinfo"})
            pages = sorted(d.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
            show_cats(pages)
        elif a.mode == "subcats":
            print(f"subcats of: {cat_title(t)}")
            d = c.api({"generator": "categorymembers", "gcmtitle": cat_title(t), "gcmtype": "subcat",
                       "gcmlimit": "500", "prop": "categoryinfo"})
            pages = sorted(d.get("query", {}).get("pages", []), key=lambda p: p["title"])
            show_cats(pages)
        else:
            print(f"files in: {cat_title(t)}")
            d = c.api({"list": "categorymembers", "cmtitle": cat_title(t), "cmtype": "file",
                       "cmlimit": str(a.limit)})
            for m in d.get("query", {}).get("categorymembers", []):
                print(f"  {m['title']}")
    print(f"(api net={c.n_api_net} cached={c.n_api_cached})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
