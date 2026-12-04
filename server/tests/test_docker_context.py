"""The Dockerfile COPY sources must survive .dockerignore (T-086, T-034c review note).

A COPY source that .dockerignore excludes breaks the image build with a confusing MISSING
error, and a glob hides which files actually ship. This test parses the COPY lines of
server/Dockerfile, strips the flags, and checks every source path against the .dockerignore
patterns (last matching pattern wins, like Docker itself).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = PROJECT_ROOT / "server" / "Dockerfile"
DOCKERIGNORE = PROJECT_ROOT / ".dockerignore"

COPY_RE = re.compile(r"^\s*COPY\s+(?:--\S+\s+)*(\S.*?)\s*$")


def copy_pairs() -> list[tuple[list[str], str]]:
    """(sources, destination) of every COPY line, flags stripped."""
    pairs = []
    for line in DOCKERFILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("COPY ") or "--from=" in line:
            continue
        m = COPY_RE.match(line)
        if not m:
            continue
        parts = m.group(1).split()
        pairs.append((parts[:-1], parts[-1]))
    return pairs


def ignored(path: str) -> bool:
    """Docker semantics: the last matching pattern wins; a directory exclude stops traversal."""
    patterns = [raw.strip() for raw in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
                if raw.strip() and not raw.startswith("#")]
    ignored_now = False
    for pat in patterns:
        neg = pat.startswith("!")
        pat = pat[1:] if neg else pat
        # gitwildmatch-ish: tail match and per-segment wildcards are enough for this repo
        segs = pat.strip("/").split("/")
        target = path.strip("/")
        if len(segs) > len(target.split("/")):
            continue
        tail = target.split("/")[-len(segs):]
        if all(re.fullmatch(s.replace("**", ".*").replace("*", "[^/]*"), t)
               for s, t in zip(segs, tail, strict=True)):
            ignored_now = not neg
    return ignored_now


@pytest.mark.parametrize("src,dst", copy_pairs(), ids=lambda v: v if isinstance(v, str) else "")
def test_copy_sources_are_not_ignored(src: list[str], dst: str) -> None:
    assert src, "COPY line without sources"
    for s in src:
        if s.startswith("--"):
            continue
        assert (PROJECT_ROOT / s).exists(), f"COPY source {s} does not exist in the build context"
        assert not ignored(s), f"COPY source {s} is excluded by .dockerignore"


def test_no_glob_sources() -> None:
    """Globs hide what ships: the image must list real files or directories."""
    for src, _dst in copy_pairs():
        for s in src:
            if s.startswith("--"):
                continue
            assert "*" not in s, f"COPY uses a glob ({s}); list the files explicitly"


def test_schedparse_files_ship_for_schedule_image() -> None:
    """/v1/infer/schedule-image imports ml.schedparse: the seven modules must ship."""
    shipped = {s for src, _dst in copy_pairs() for s in src if s.startswith("ml/schedparse/")}
    assert shipped == {
        "ml/schedparse/__init__.py", "ml/schedparse/cells.py", "ml/schedparse/grid.py",
        "ml/schedparse/parse.py", "ml/schedparse/text.py", "ml/schedparse/segparse.py",
        "ml/schedparse/pipeline.py",
    }
