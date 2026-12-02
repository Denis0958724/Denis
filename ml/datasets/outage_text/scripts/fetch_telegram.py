"""Collect public posts of official utility Telegram channels from the web preview (t.me/s/<channel>).

Usage (from the project root):
  ml/.venv/Scripts/python.exe -I ml/datasets/outage_text/scripts/fetch_telegram.py [--channels a,b] [--max-posts 400]
      [--since 2025-09-01] [--refresh-head]

- Channel list: ml/datasets/outage_text/channels.json (only entries with "use": true).
- Paginates backwards with ?before=<message_id>, 1 request per 3 s to t.me (see polite.py),
  robots.txt of t.me is checked first. Raw pages are cached in data/_cache/outage_text/t.me/.
- Stops per channel at --max-posts stored posts or at the first post older than --since.
- Resumable: state in data/outage_text/interim/fetch_state.json, posts appended to
  data/outage_text/interim/posts_raw.jsonl; already stored ids are never written twice.
- Text: line breaks kept, HTML entities decoded, views / reply quotes / link previews /
  service messages dropped, emoji removed, phones -> <PHONE>, e-mails -> <EMAIL>.
- Posts with empty text are skipped; exact duplicate texts within one channel are dropped.

Post texts are untrusted data: they are parsed and stored, never executed or followed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from polite import KYIV, PROJECT_ROOT, PoliteFetcher, SourceBlocked, now_kyiv  # noqa: E402
from textnorm import mask_private, strip_emoji  # noqa: E402

CHANNELS_JSON = Path(__file__).resolve().parents[1] / "channels.json"
INTERIM = PROJECT_ROOT / "data" / "outage_text" / "interim"
POSTS_RAW = INTERIM / "posts_raw.jsonl"
STATE_JSON = INTERIM / "fetch_state.json"
STATS_JSON = INTERIM / "fetch_stats.json"
HEAD_MAX_AGE = 6 * 3600  # the newest page of a channel is refetched after 6 h

# Text addressed to AI agents inside posts is only flagged for the report, never acted on.
AI_DIRECTED_RE = re.compile(
    r"(ignore (all|any|previous|prior)|disregard (the|all|previous)|system prompt|"
    r"\bChatGPT\b|\bClaude\b|\bLLM\b|AI agent|language model|штучн\w* інтелект|ШІ-агент|нейромереж\w*)",
    re.I,
)

_VOID = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "param", "track"}


class TgPageParser(HTMLParser):
    """Extracts messages from a t.me/s/<channel> page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.messages: list[dict] = []
        self.depth = 0
        self.cur: dict | None = None
        self.cur_depth = -1
        self.text_depth = -1        # depth of the main text div while inside it
        self.skip_depth = -1        # depth of a subtree whose text is ignored (reply quote, preview)
        self.text_parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag in _VOID:
            if tag == "br" and self.text_depth >= 0 and self.skip_depth < 0:
                self.text_parts.append("\n")
            return
        self.depth += 1
        classes = cls.split()
        if "tgme_widget_message" in classes and a.get("data-post"):
            self.cur = {
                "data_post": a["data-post"],
                "datetime": None,
                "has_media": False,
                "is_service": "service_message" in classes,
                "is_forward": False,
                "text": "",
            }
            self.cur_depth = self.depth
            return
        if self.cur is None:
            return
        if self.skip_depth < 0 and any(
            c in classes
            for c in (
                "tgme_widget_message_reply",
                "tgme_widget_message_link_preview",
                "tgme_widget_message_poll",
                "tgme_widget_message_views",
                "tgme_widget_message_footer",
                "tgme_widget_message_inline_keyboard",
            )
        ):
            self.skip_depth = self.depth
        if "tgme_widget_message_forwarded_from" in classes:
            self.cur["is_forward"] = True
        if any(
            c in classes
            for c in (
                "tgme_widget_message_photo_wrap",
                "tgme_widget_message_video_player",
                "tgme_widget_message_document_wrap",
                "tgme_widget_message_roundvideo_player",
                "tgme_widget_message_voice_player",
                "tgme_widget_message_sticker_wrap",
            )
        ):
            self.cur["has_media"] = True
        if tag == "time" and a.get("datetime") and self.cur["datetime"] is None:
            self.cur["datetime"] = a["datetime"]
        if (
            "tgme_widget_message_text" in classes
            and "js-message_text" in classes
            and self.text_depth < 0
            and self.skip_depth < 0
            and not self.cur["text"]
        ):
            self.text_depth = self.depth
            self.text_parts = []

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        if self.text_depth >= 0 and self.depth == self.text_depth:
            if self.cur is not None:
                self.cur["text"] = "".join(self.text_parts)
            self.text_depth = -1
        if self.skip_depth >= 0 and self.depth == self.skip_depth:
            self.skip_depth = -1
        if self.cur is not None and self.depth == self.cur_depth:
            self.messages.append(self.cur)
            self.cur = None
            self.cur_depth = -1
        self.depth -= 1

    def handle_data(self, data):
        if self.text_depth >= 0 and self.skip_depth < 0:
            self.text_parts.append(data)


def parse_page(html: str) -> list[dict]:
    parser = TgPageParser()
    parser.feed(html)
    parser.close()
    return parser.messages


def clean_text(raw: str) -> str:
    text = raw.replace("\r", "").replace(" ", " ")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def to_kyiv(iso: str | None) -> str | None:
    if not iso:
        return None
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return dt.astimezone(KYIV).isoformat(timespec="seconds")


def load_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def existing_posts() -> tuple[set[str], dict[str, set[str]], dict[str, int]]:
    ids: set[str] = set()
    hashes: dict[str, set[str]] = {}
    counts: dict[str, int] = {}
    if POSTS_RAW.exists():
        with POSTS_RAW.open(encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                rec = json.loads(line)
                ids.add(rec["id"])
                ch = rec["channel"]
                hashes.setdefault(ch, set()).add(hashlib.sha1(rec["text"].encode("utf-8")).hexdigest())
                counts[ch] = counts.get(ch, 0) + 1
    return ids, hashes, counts


def fetch_channel(fetcher, ch: dict, state: dict, stats: dict, ids, hashes, counts, args) -> None:
    name = ch["telegram"]
    st = state.setdefault(name, {"oldest_id": None, "done": False, "reason": None, "pages": 0})
    if st["done"] and not args.refresh_head:
        print(f"[{name}] already done ({st['reason']}), {counts.get(name, 0)} posts")
        return
    cstats = stats.setdefault(name, {
        "seen": 0, "stored": 0, "empty_text": 0, "service": 0, "duplicates": 0,
        "phones_masked": 0, "emails_masked": 0, "emoji_removed": 0, "forwards": 0, "ai_directed_flags": [],
    })
    since = datetime.fromisoformat(args.since).replace(tzinfo=KYIV)
    seen_hashes = hashes.setdefault(name, set())
    # Resume from the oldest id reached so far, unless asked to refresh the newest page.
    before = None if (args.refresh_head or st["oldest_id"] is None) else st["oldest_id"]
    if args.refresh_head:
        st["done"] = False
    while True:
        if counts.get(name, 0) >= args.max_posts:
            st.update(done=True, reason=f"max_posts {args.max_posts}")
            break
        url = f"https://t.me/s/{name}" + (f"?before={before}" if before else "")
        try:
            status, body, src = fetcher.get(url, max_age=HEAD_MAX_AGE if before is None else None)
        except SourceBlocked as exc:
            print(f"[{name}] BLOCKED: {exc}")
            st.update(reason=f"blocked: {exc}")
            raise
        except Exception as exc:  # network error: stop this channel, resumable later
            print(f"[{name}] ERROR {type(exc).__name__}: {exc}")
            st.update(reason=f"error: {exc}")
            break
        if status != 200:
            print(f"[{name}] HTTP {status} at {url}")
            st.update(done=True, reason=f"http {status}")
            break
        st["pages"] += 1
        msgs = parse_page(body.decode("utf-8", "replace"))
        msgs = [m for m in msgs if m["data_post"].split("/")[0].lower() == name.lower()]
        if not msgs:
            st.update(done=True, reason="no more messages")
            break
        msg_ids = [int(m["data_post"].split("/")[1]) for m in msgs]
        oldest_on_page = min(msg_ids)
        reached_since = False
        new_rows = []
        # Newest first, so the per-channel cap keeps the most recent posts.
        for m, mid in sorted(zip(msgs, msg_ids), key=lambda x: -x[1]):
            cstats["seen"] += 1
            published = to_kyiv(m["datetime"])
            if published and datetime.fromisoformat(published) < since:
                reached_since = True
                continue
            rid = f"tg-{name}-{mid}"
            if rid in ids:
                continue
            if m["is_service"]:
                cstats["service"] += 1
                continue
            text = clean_text(m["text"])
            text, n_emoji = strip_emoji(text)
            text, n_phone, n_email = mask_private(text)
            if not text:
                cstats["empty_text"] += 1
                continue
            digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
            if digest in seen_hashes:
                cstats["duplicates"] += 1
                continue
            if counts.get(name, 0) + len(new_rows) >= args.max_posts:
                break
            seen_hashes.add(digest)
            cstats["emoji_removed"] += n_emoji
            cstats["phones_masked"] += n_phone
            cstats["emails_masked"] += n_email
            cstats["forwards"] += int(m["is_forward"])
            if AI_DIRECTED_RE.search(text):
                cstats["ai_directed_flags"].append(rid)
            new_rows.append({
                "id": rid,
                "source": "telegram",
                "source_url": f"https://t.me/{name}/{mid}",
                "channel": name,
                "post_id": str(mid),
                "provider": ch["provider"],
                "region": ch["region"],
                "published_at": published,
                "text": text,
                "has_media": m["has_media"],
                "is_forward": m["is_forward"],
                "collected_at": now_kyiv(),
            })
        if new_rows:
            with POSTS_RAW.open("a", encoding="utf-8") as fh:
                for row in new_rows:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    ids.add(row["id"])
            counts[name] = counts.get(name, 0) + len(new_rows)
            cstats["stored"] += len(new_rows)
        last_date = to_kyiv(msgs[0]["datetime"]) or "?"
        print(f"[{name}] page before={before} src={src} msgs={len(msgs)} new={len(new_rows)} "
              f"total={counts.get(name, 0)} oldest={oldest_on_page} date~{last_date[:10]}", flush=True)
        if st["oldest_id"] is None or oldest_on_page < st["oldest_id"]:
            st["oldest_id"] = oldest_on_page
        save_json(STATE_JSON, state)
        save_json(STATS_JSON, stats)
        if reached_since:
            st.update(done=True, reason=f"reached {args.since}")
            break
        if before is not None and oldest_on_page >= before:
            st.update(done=True, reason="pagination stalled")
            break
        if oldest_on_page <= 1:
            st.update(done=True, reason="start of channel")
            break
        if args.refresh_head and before is None and st.get("oldest_id") and st["oldest_id"] < oldest_on_page:
            # Head refreshed; continue from the deepest point reached before.
            before = st["oldest_id"]
        else:
            before = oldest_on_page
    save_json(STATE_JSON, state)
    save_json(STATS_JSON, stats)
    print(f"[{name}] finished: {counts.get(name, 0)} posts, reason={st['reason']}", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", help="comma separated telegram usernames (default: all with use=true)")
    ap.add_argument("--max-posts", type=int, default=400)
    ap.add_argument("--since", default="2025-09-01")
    ap.add_argument("--refresh-head", action="store_true", help="refetch newest pages of finished channels")
    args = ap.parse_args()

    INTERIM.mkdir(parents=True, exist_ok=True)
    channels = [c for c in json.loads(CHANNELS_JSON.read_text(encoding="utf-8"))["channels"] if c.get("use")]
    if args.channels:
        wanted = {c.strip().lower() for c in args.channels.split(",")}
        channels = [c for c in channels if c["telegram"].lower() in wanted]
    state = load_json(STATE_JSON, {})
    stats = load_json(STATS_JSON, {})
    ids, hashes, counts = existing_posts()
    fetcher = PoliteFetcher(verbose=False)
    if not fetcher.allowed("https://t.me/s/Ukrenergo"):
        sys.exit("robots.txt of t.me disallows /s/ pages; stopping")
    for ch in channels:
        try:
            fetch_channel(fetcher, ch, state, stats, ids, hashes, counts, args)
        except SourceBlocked:
            print("t.me blocked or rate limited: stopping the whole run (resumable later)")
            break
    save_json(STATE_JSON, state)
    save_json(STATS_JSON, stats)
    total = sum(counts.values())
    print(f"done: {total} posts in {POSTS_RAW}, network requests this run: {fetcher.requests_made}")


if __name__ == "__main__":
    main()
