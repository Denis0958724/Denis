"""Tools for agent labelers of D4: show a batch compactly, then turn compact decisions into records.

    apply_labels.py show  data/outage_text/batches/batch_003.jsonl [--blind]
        Prints each post: id, date, provider, text (and the rules-v1 draft unless --blind).
    apply_labels.py apply data/outage_text/batches/batch_003.jsonl data/outage_text/decisions/batch_003.jsonl \
                          --out data/outage_text/labeled/batch_003.jsonl --annotator claude-code:claude-opus-5-5
        Decisions file: one JSON per line
            {"id": "...", "label": "new_schedule", "date_ref": "2026-11-05" | null, "uncertain": false,
             "entities": [{"type": "QUEUE", "text": "3.1", "norm": "3.1", "occ": 0}, ...]}
        `occ` = which occurrence of `text` in the post (0-based, default 0). Offsets are computed here.
        Shortcut when the rules-v1 entities are mostly right:
            {"id": "...", "label": "...", "date_ref": ..., "keep_rules": true, "drop": [3, 5],
             "fix_norm": {"4": "08:00"}, "add": [{"type": "PLACE", "text": "Олександрія", "norm": "Олександрія"}]}
        (indices refer to the numbered rules-v1 list printed by `show`).
        Every post of the batch must have exactly one decision. Errors are printed and the output is
        not written while any error remains.
"""
import argparse
import json
import re
import sys
from pathlib import Path

LABELS = {"new_schedule", "schedule_change", "emergency_outage", "restoration", "offtopic"}
ETYPES = {"REGION", "PLACE", "QUEUE", "START", "END", "DATE_REF"}
RE_TIME = re.compile(r"^(?:[01]\d|2[0-4]):[0-5]\d$")
RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_QUEUE = re.compile(r"^\d{1,2}(?:\.\d{1,2})?(?:-\d{1,2}(?:\.\d{1,2})?)?$")


def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def cmd_show(a) -> int:
    out = sys.stdout
    for i, r in enumerate(read_jsonl(a.batch)):
        out.write(f"===== [{i}] id={r['id']} | {r['published_at'][:16]} | {r['provider']} | region={r['region']}\n")
        out.write(r["text"].strip() + "\n")
        if not a.blind:
            ab = {"REGION": "R", "PLACE": "P", "QUEUE": "Q", "START": "S", "END": "E", "DATE_REF": "D"}
            ents = " ".join(f"{k}:{ab.get(e['type'], e['type'])}:{e['text']}"
                            + ("" if e.get("norm") == e["text"] else f">{e.get('norm')}")
                            for k, e in enumerate(r.get("entities", [])))
            out.write(f"--- rules-v1: {r.get("label")} ({r.get("rule_confidence")}) date_ref={r.get("date_ref")} | codes R=REGION P=PLACE Q=QUEUE S=START E=END D=DATE_REF, k:code:text>norm | {ents}\n")
    return 0


def find_occ(text: str, sub: str, occ: int):
    start = -1
    for _ in range(occ + 1):
        start = text.find(sub, start + 1)
        if start < 0:
            return None
    return start


def cmd_apply(a) -> int:
    batch = {r["id"]: r for r in read_jsonl(a.batch)}
    decs = read_jsonl(a.decisions)
    errs, out = [], []
    seen = set()
    for d in decs:
        rid = d.get("id")
        if rid not in batch:
            errs.append(f"{rid}: id not in batch")
            continue
        if rid in seen:
            errs.append(f"{rid}: duplicate decision")
            continue
        seen.add(rid)
        r = dict(batch[rid])
        if d.get("label") not in LABELS:
            errs.append(f"{rid}: bad label {d.get('label')!r}")
            continue
        dr = d.get("date_ref")
        if dr is not None and not RE_DATE.match(str(dr)):
            errs.append(f"{rid}: bad date_ref {dr!r}")
        ents = []
        if d.get("keep_rules"):
            drop = {int(x) for x in d.get("drop", [])}
            fix = {int(k): v for k, v in d.get("fix_norm", {}).items()}
            for k, e in enumerate(batch[rid].get("entities", [])):
                if k in drop:
                    continue
                e = dict(e)
                if k in fix:
                    e["norm"] = fix[k]
                if e["type"] in ("START", "END") and not (isinstance(e.get("norm"), str) and RE_TIME.match(e["norm"])):
                    errs.append(f"{rid}: rules entity {k} has bad time norm {e.get('norm')!r}; fix_norm or drop it")
                if e["type"] == "QUEUE" and not (isinstance(e.get("norm"), str) and RE_QUEUE.match(e["norm"])):
                    errs.append(f"{rid}: rules entity {k} has bad queue norm {e.get('norm')!r}; fix_norm or drop it")
                ents.append({"type": e["type"], "start": e["start"], "end": e["end"], "text": e["text"], "norm": e.get("norm")})
        for e in d.get("entities", []) + d.get("add", []):
            t, txt, norm, occ = e.get("type"), e.get("text", ""), e.get("norm"), int(e.get("occ", 0))
            if t not in ETYPES:
                errs.append(f"{rid}: bad entity type {t!r}")
                continue
            s = find_occ(r["text"], txt, occ) if txt else None
            if s is None:
                errs.append(f"{rid}: entity text not found: {t} {txt!r} occ={occ}")
                continue
            if t in ("START", "END") and not (isinstance(norm, str) and RE_TIME.match(norm)):
                errs.append(f"{rid}: bad time norm {norm!r} for {txt!r}")
            if t == "QUEUE" and not (isinstance(norm, str) and RE_QUEUE.match(norm)):
                errs.append(f"{rid}: bad queue norm {norm!r} for {txt!r}")
            ents.append({"type": t, "start": s, "end": s + len(txt), "text": txt, "norm": norm})
        ents.sort(key=lambda e: (e["start"], e["end"]))
        r.update({"label": d["label"], "date_ref": dr, "entities": ents, "annotator": a.annotator,
                  "uncertain": bool(d.get("uncertain", False)), "reviewed": False})
        for k in ("rule_hits",):
            r.pop(k, None)
        out.append(r)
    missing = set(batch) - seen
    for m in sorted(missing):
        errs.append(f"{m}: no decision")
    if errs:
        print(f"{len(errs)} errors, nothing written:")
        for e in errs:
            print("  " + e)
        return 1
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"ok: {len(out)} records -> {a.out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("batch")
    s.add_argument("--blind", action="store_true")
    p = sub.add_parser("apply")
    p.add_argument("batch")
    p.add_argument("decisions")
    p.add_argument("--out", required=True)
    p.add_argument("--annotator", required=True)
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    return cmd_show(a) if a.cmd == "show" else cmd_apply(a)


if __name__ == "__main__":
    sys.exit(main())
