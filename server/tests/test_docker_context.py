"""The Dockerfile COPY sources must survive .dockerignore (T-086, T-034c review note).

A COPY source that .dockerignore excludes breaks the image build with a confusing MISSING
error, and a glob hides which files actually ship. This test parses the COPY lines of
server/Dockerfile, strips the flags, and checks every source path against the .dockerignore
patterns with Docker's own rules (moby patternmatcher, used by BuildKit): a pattern is anchored
at the context root, matches the path itself or any parent directory, and the last matching
pattern decides; a leading "!" re-includes.
"""
from __future__ import annotations

import posixpath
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


def _pattern_regex(pattern: str) -> re.Pattern[str]:
    """Docker wildcards: ** spans any number of path segments; * and ? stay inside one segment."""
    out: list[str] = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out))


def _clean(path: str) -> str:
    cleaned = posixpath.normpath(path.replace("\\", "/"))
    return "" if cleaned == "." else cleaned.lstrip("/")


def _dockerignore_patterns() -> list[str]:
    return [raw.strip() for raw in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
            if raw.strip() and not raw.strip().startswith("#")]


def ignored(path: str, patterns: list[str] | None = None) -> bool:
    """True if Docker would leave `path` out of the build context."""
    if patterns is None:
        patterns = _dockerignore_patterns()
    excluded = False
    segments = _clean(path).split("/")
    for pattern in patterns:
        negated = pattern.startswith("!")
        regex = _pattern_regex(_clean(pattern[1:] if negated else pattern))
        if any(regex.fullmatch("/".join(segments[:k])) for k in range(1, len(segments) + 1)):
            excluded = not negated
    return excluded


def test_matcher_follows_docker_rules() -> None:
    """The checker itself: a parent-directory pattern excludes the files below it, a pattern
    without '**' is anchored at the root, and a later '!' re-includes."""
    assert ignored("ml/text/infer.py", ["ml/text"])
    assert not ignored("ml/text/infer.py", ["*.py"])
    assert not ignored("ml/text/infer.py", ["ml/text/*", "!ml/text/"])
    assert ignored("ml/text/infer.py", ["ml/text/*"])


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
    """/v1/infer/schedule-image imports ml.schedparse: the nine modules must ship."""
    shipped = {s for src, _dst in copy_pairs() for s in src if s.startswith("ml/schedparse/")}
    assert shipped == {
        "ml/schedparse/__init__.py", "ml/schedparse/cells.py", "ml/schedparse/grid.py",
        "ml/schedparse/parse.py", "ml/schedparse/text.py", "ml/schedparse/segparse.py",
        "ml/schedparse/pipeline.py", "ml/schedparse/cards.py", "ml/schedparse/rows.py",
    }
