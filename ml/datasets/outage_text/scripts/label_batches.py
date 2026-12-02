"""D4 labeling workflow: export batches for labelers, import and validate, review sample, finalize.

Input: data/outage_text/interim/posts_prelabeled.jsonl (rules-v1 drafts, see prelabel_rules.py).

    label_batches.py export --target 1800 --batch 100
        Picks posts for labeling: near-duplicate texts collapsed (digits and dates normalised),
        stratified by provider and by rule label so that rare labels and hard negatives are present.
        Writes data/outage_text/batches/batch_NNN.jsonl (drafts with rules-v1 labels).
    label_batches.py import
        Reads data/outage_text/labeled/batch_NNN.jsonl (the same records after a labeler fixed them),
        validates every record (label set, entity types, offsets, norm formats) and writes
        data/outage_text/interim/labeled_all.jsonl + a report of invalid records.
    label_batches.py review-sample --frac 0.15
        Deterministic 15 % sample (stratified by label) -> data/outage_text/review/review_NNN.jsonl.
    label_batches.py review-score
        Compares data/outage_text/review/reviewed_NNN.jsonl with the labeled records:
        label error rate, entity precision and recall by type. Writes review_report.json.
    label_batches.py finalize
        Applies review fixes, assigns splits (test = held-out channels ~15 %, val = latest 15 % of
        the remaining channels by time), writes ml/datasets/outage_text/posts.jsonl and STATS.md.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "data" / "outage_text"
DS = ROOT / "ml" / "datasets" / "outage_text"
LABELS = ["new_schedule", "schedule_change", "emergency_outage", "restoration", "offtopic"]
ETYPES = {"REGION", "PLACE", "QUEUE", "START", "END", "DATE_REF"}
RE_TIME = re.compile(r"^(?:[01]\d|2[0-4]):[0-5]\d$")
RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_QUEUE = re.compile(r"^\d{1,2}(?:\.\d{1,2})?(?:-\d{1,2}(?:\.\d{1,2})?)?$")
KYIV = timezone(timedelta(hours=2))


def read_jsonl(p: Path):
    with p.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(p: Path, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def norm_text(t: str) -> str:
    t = t.lower()
    t = re.sub(r"\d+", "0", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def h(s: str) -> int:
    return int(hashlib.sha1(s.encode("utf-8")).hexdigest(), 16)


def truncate(p: dict, max_chars: int) -> dict:
    """Cut long posts (address lists) at a line break before max_chars; the text classifier reads
    at most ~512 tokens anyway. Entities beyond the cut are dropped. Marks text_truncated."""
    t = p["text"]
    if len(t) <= max_chars:
        return dict(p, text_truncated=False)
    cut = t.rfind("\n", 0, max_chars)
    if cut < max_chars // 2:
        cut = t.rfind(" ", 0, max_chars)
    q = dict(p)
    q["text"] = t[:cut].rstrip()
    q["text_truncated"] = True
    q["text_full_len"] = len(t)
    q["entities"] = [e for e in p.get("entities", []) if e["end"] <= len(q["text"])]
    return q


def cmd_export(a) -> int:
    posts = read_jsonl(DATA / "interim" / "posts_prelabeled.jsonl")
    seen, uniq = set(), []
    for p in sorted(posts, key=lambda r: r["published_at"]):
        k = norm_text(p["text"])[:400]
        if k in seen:
            continue
        seen.add(k)
        uniq.append(p)
    # stratify: round robin over (rule label) buckets, inside a bucket round robin over providers
    buckets = defaultdict(lambda: defaultdict(list))
    for p in uniq:
        buckets[p.get("label", "offtopic")][p.get("provider", "?")].append(p)
    for lab in buckets:
        for prov in buckets[lab]:
            buckets[lab][prov].sort(key=lambda r: h("d4:" + r["id"]))
    # label quotas: rare labels first get everything up to their share
    share = {"new_schedule": 0.25, "schedule_change": 0.15, "emergency_outage": 0.2, "restoration": 0.12,
             "offtopic": 0.28}
    picked = []
    for lab in LABELS:
        quota = int(a.target * share[lab])
        provs = buckets.get(lab, {})
        lists = [provs[k] for k in sorted(provs)]
        pos = [0] * len(lists)
        got = 0
        while got < quota and any(pos[i] < len(l) for i, l in enumerate(lists)):
            for i, l in enumerate(lists):
                if pos[i] < len(l) and got < quota:
                    picked.append(l[pos[i]])
                    pos[i] += 1
                    got += 1
    # fill the remainder from whatever is left, deterministic order
    ids = {p["id"] for p in picked}
    rest = sorted((p for p in uniq if p["id"] not in ids), key=lambda r: h("fill:" + r["id"]))
    picked += rest[: max(0, a.target - len(picked))]
    picked.sort(key=lambda r: h("batch:" + r["id"]))
    picked = [truncate(p, a.max_chars) for p in picked]
    out = DATA / "batches"
    for old_batch in out.glob("batch_*.jsonl"):
        old_batch.unlink()
    for i in range(0, len(picked), a.batch):
        write_jsonl(out / f"batch_{i // a.batch:03d}.jsonl", picked[i:i + a.batch])
    print(f"unique posts {len(uniq)} of {len(posts)}; exported {len(picked)} in "
          f"{(len(picked) + a.batch - 1) // a.batch} batches")
    print("rule labels in export:", dict(Counter(p.get("label") for p in picked)))
    print("providers in export:", len({p.get('provider') for p in picked}))
    return 0


def validate(r) -> list[str]:
    errs = []
    for k in ("id", "channel", "post_id", "text", "label", "entities", "published_at"):
        if k not in r:
            errs.append(f"missing {k}")
    if errs:
        return errs
    if r["label"] not in LABELS:
        errs.append(f"bad label {r['label']}")
    t = r["text"]
    for e in r["entities"]:
        if e.get("type") not in ETYPES:
            errs.append(f"bad entity type {e.get('type')}")
            continue
        s, en = e.get("start"), e.get("end")
        if not (isinstance(s, int) and isinstance(en, int) and 0 <= s < en <= len(t)):
            errs.append(f"bad offsets {e}")
            continue
        if t[s:en] != e.get("text"):
            errs.append(f"text mismatch at {s}:{en}: {t[s:en]!r} != {e.get('text')!r}")
        n = e.get("norm")
        if e["type"] in ("START", "END") and not (isinstance(n, str) and RE_TIME.match(n)):
            errs.append(f"bad time norm {n!r}")
        if e["type"] == "QUEUE" and not (isinstance(n, str) and RE_QUEUE.match(n)):
            errs.append(f"bad queue norm {n!r}")
    dr = r.get("date_ref")
    if dr is not None and not RE_DATE.match(str(dr)):
        errs.append(f"bad date_ref {dr!r}")
    return errs


def cmd_import(a) -> int:
    src = sorted((DATA / "labeled").glob("batch_*.jsonl"))
    good, bad = [], []
    for p in src:
        for r in read_jsonl(p):
            errs = validate(r)
            (bad if errs else good).append((p.name, r, errs))
    write_jsonl(DATA / "interim" / "labeled_all.jsonl", [r for _, r, _ in good])
    with (DATA / "interim" / "labeled_invalid.txt").open("w", encoding="utf-8") as f:
        for name, r, errs in bad:
            f.write(f"{name} {r.get('id')}: {'; '.join(errs)}\n")
    print(f"batches {len(src)}; valid {len(good)}; invalid {len(bad)} (see interim/labeled_invalid.txt)")
    print("labels:", dict(Counter(r["label"] for _, r, _ in good)))
    return 0


def cmd_review_sample(a) -> int:
    rows = read_jsonl(DATA / "interim" / "labeled_all.jsonl")
    by = defaultdict(list)
    for r in rows:
        by[r["label"]].append(r)
    pick = []
    for lab, lst in by.items():
        lst.sort(key=lambda r: h("review:" + r["id"]))
        pick += lst[: max(1, round(len(lst) * a.frac))]
    pick.sort(key=lambda r: h("rb:" + r["id"]))
    out = DATA / "review"
    for i in range(0, len(pick), 100):
        write_jsonl(out / f"review_{i // 100:03d}.jsonl", pick[i:i + 100])
    print(f"review sample {len(pick)} of {len(rows)} ({len(pick) / max(1, len(rows)):.1%})")
    return 0


def ent_set(r, typ=None):
    return {(e["type"], e["start"], e["end"]) for e in r["entities"] if typ is None or e["type"] == typ}


def cmd_review_score(a) -> int:
    lab = {r["id"]: r for r in read_jsonl(DATA / "interim" / "labeled_all.jsonl")}
    rev = []
    for p in sorted((DATA / "review").glob("reviewed_*.jsonl")):
        rev += read_jsonl(p)
    n = len(rev)
    label_err = sum(1 for r in rev if r["id"] in lab and lab[r["id"]]["label"] != r["label"])
    per_type = {}
    for t in sorted(ETYPES):
        tp = fp = fn = 0
        for r in rev:
            if r["id"] not in lab:
                continue
            gold, pred = ent_set(r, t), ent_set(lab[r["id"]], t)
            tp += len(gold & pred)
            fp += len(pred - gold)
            fn += len(gold - pred)
        per_type[t] = {"precision": round(tp / (tp + fp), 3) if tp + fp else None,
                       "recall": round(tp / (tp + fn), 3) if tp + fn else None, "gold": tp + fn}
    rep = {"reviewed": n, "label_errors": label_err, "label_error_rate": round(label_err / n, 4) if n else None,
           "entities": per_type, "generated_at": datetime.now(KYIV).isoformat(timespec="seconds")}
    (DS / "review_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


def cmd_finalize(a) -> int:
    rows = {r["id"]: r for r in read_jsonl(DATA / "interim" / "labeled_all.jsonl")}
    # second check of records the first labeler marked uncertain (not blind, newer guidelines)
    for p in sorted((DATA / "review").glob("uncertain_checked_*.jsonl")):
        for r in read_jsonl(p):
            if r["id"] in rows and not validate(r):
                r["second_check"] = True
                rows[r["id"]] = r
    # blind review sample overrides everything (independent labels, used for the error rate)
    for p in sorted((DATA / "review").glob("reviewed_*.jsonl")):
        for r in read_jsonl(p):
            if r["id"] in rows and not validate(r):
                r["reviewed"] = True
                rows[r["id"]] = r
    rows = list(rows.values())
    # test: whole channels held out, chosen deterministically until ~15 % of posts
    by_ch = defaultdict(list)
    for r in rows:
        by_ch[r["channel"]].append(r)
    order = sorted(by_ch, key=lambda c: h("test-ch:" + c))
    test_ch, n_test = set(), 0
    for c in order:
        if n_test >= 0.15 * len(rows):
            break
        if n_test + len(by_ch[c]) > 0.22 * len(rows):
            continue
        test_ch.add(c)
        n_test += len(by_ch[c])
    rest = sorted((r for r in rows if r["channel"] not in test_ch), key=lambda r: r["published_at"])
    n_val = round(0.15 * len(rows))
    val_ids = {r["id"] for r in rest[-n_val:]} if n_val else set()
    for r in rows:
        r["split"] = "test" if r["channel"] in test_ch else ("val" if r["id"] in val_ids else "train")
    rows.sort(key=lambda r: (r["split"], r["published_at"], r["id"]))
    write_jsonl(DS / "posts.jsonl", rows)
    tab = defaultdict(Counter)
    for r in rows:
        tab[r["label"]][r["split"]] += 1
    now = datetime.now(KYIV).strftime("%Y-%m-%d %H:%M")
    L = ["# D4 outage_text: статистика", "", f"Генерируется `scripts/label_batches.py finalize`. Обновлено: {now} (Киев).", "",
         f"Всего постов: {len(rows)}. Каналов: {len(by_ch)}. Тестовые каналы (нет в train): {', '.join(sorted(test_ch))}.", "",
         "| Метка | train | val | test | всего |", "|---|---|---|---|---|"]
    for lab in LABELS:
        t = tab[lab]
        L.append(f"| {lab} | {t['train']} | {t['val']} | {t['test']} | {sum(t.values())} |")
    ents = Counter(e["type"] for r in rows for e in r["entities"])
    L += ["", "Сущности: " + ", ".join(f"{k} {v}" for k, v in sorted(ents.items())),
          "", "Слепая повторная разметка ревьюером (выборка 15 %): " + str(sum(1 for r in rows if r.get("reviewed"))),
          "Вторая проверка записей, где первый разметчик не уверен: " + str(sum(1 for r in rows if r.get("second_check"))),
          "Остались неуверенными: " + str(sum(1 for r in rows if r.get("uncertain"))), ""]
    (DS / "STATS.md").write_text("\n".join(L), encoding="utf-8", newline="\n")
    print("\n".join(L))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--target", type=int, default=1800)
    e.add_argument("--batch", type=int, default=100)
    e.add_argument("--max-chars", type=int, default=1500)
    sub.add_parser("import")
    r = sub.add_parser("review-sample")
    r.add_argument("--frac", type=float, default=0.15)
    sub.add_parser("review-score")
    sub.add_parser("finalize")
    a = ap.parse_args()
    return {"export": cmd_export, "import": cmd_import, "review-sample": cmd_review_sample,
            "review-score": cmd_review_score, "finalize": cmd_finalize}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
