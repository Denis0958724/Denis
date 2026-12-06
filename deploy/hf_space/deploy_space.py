"""Publish the Svitlo-Planer FastAPI server to a Hugging Face Space (Docker, free CPU).

What it does:
1. Assembles a minimal Space folder: server/ (no venv, caches, tests), the pure-Python
   ml/text and ml/schedparse modules, ml/models (ONNX + JSON), the Dockerfile with
   INSTALL_INFER=1 (server-side photo parsing on), and a README.md with the Space header.
2. With --upload: creates the Space if needed and uploads the folder, then copies the
   VAPID_* and ALERTS_IN_UA_TOKEN values from the local .env into Space secrets
   (values are never printed) and sets SVITLO_CORS_ORIGINS when --cors is given.

The Hugging Face write token is read from HF_TOKEN in the environment or in the
project's .env file. Denis creates the token himself; it never goes into git or chat.

Usage (from the project root, ml venv has huggingface_hub):
  ml\\.venv\\Scripts\\python.exe deploy\\hf_space\\deploy_space.py --space OWNER/svitlo-planer
  ml\\.venv\\Scripts\\python.exe deploy\\hf_space\\deploy_space.py --space OWNER/svitlo-planer --upload
  ml\\.venv\\Scripts\\python.exe deploy\\hf_space\\deploy_space.py --space OWNER/svitlo-planer --upload --cors https://svitlo-planer.pages.dev
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRET_KEYS = ("VAPID_PRIVATE_KEY", "VAPID_PUBLIC_KEY", "VAPID_SUBJECT", "ALERTS_IN_UA_TOKEN")
SERVER_SKIP_DIRS = {".venv", "cache", "tests", "research", "__pycache__", ".pytest_cache", ".ruff_cache"}
SERVER_SKIP_SUFFIXES = {".db", ".sqlite", ".db-wal", ".db-shm", ".pyc", ".log", ".tmp"}

SPACE_README = """---
title: Svitlo-Planer API
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: Backend for Svitlo-Planer, power outage schedules for Ukraine
---

Backend API for Svitlo-Planer (FastAPI). Health check: `/v1/health`.
Source code: https://github.com/Denis0958724/Denis
"""


def read_env_file() -> dict[str, str]:
    env: dict[str, str] = {}
    path = ROOT / ".env"
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
        if m and m.group(2):
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env


def space_host(space: str) -> str:
    owner, name = space.split("/", 1)
    return "https://" + re.sub(r"[^a-z0-9-]", "-", f"{owner}-{name}".lower()) + ".hf.space"


def copy_server(dst: Path) -> None:
    src = ROOT / "server"
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        if any(part in SERVER_SKIP_DIRS for part in rel.parts):
            continue
        if path.is_dir() or path.suffix in SERVER_SKIP_SUFFIXES:
            continue
        out = dst / "server" / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out)


def assemble(stage: Path) -> None:
    copy_server(stage)
    for pkg in ("text", "schedparse"):
        out = stage / "ml" / pkg
        out.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "ml" / pkg).glob("*.py"):
            shutil.copy2(f, out / f.name)
    models = stage / "ml" / "models"
    models.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "ml" / "models").iterdir():
        if f.suffix in (".onnx", ".json"):
            shutil.copy2(f, models / f.name)

    dockerfile = (ROOT / "server" / "Dockerfile").read_text(encoding="utf-8")
    n = dockerfile.count("ARG INSTALL_INFER=0")
    if n < 2:
        sys.exit(f"Dockerfile layout changed: expected 'ARG INSTALL_INFER=0' in each stage, found {n}")
    (stage / "Dockerfile").write_text(dockerfile.replace("ARG INSTALL_INFER=0", "ARG INSTALL_INFER=1"), encoding="utf-8")
    (stage / "README.md").write_text(SPACE_README, encoding="utf-8")

    # The Dockerfile copies these explicitly; fail early if one is missing.
    for m in re.finditer(r"^COPY [^\n]*", dockerfile, flags=re.MULTILINE):
        if "--from=" in m.group(0):
            continue
        for token in m.group(0).split()[1:-1]:
            if token.startswith("--"):
                continue
            if not (stage / token.rstrip("/")).exists():
                sys.exit(f"Missing in Space folder: {token}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", required=True, help="OWNER/NAME of the Hugging Face Space")
    ap.add_argument("--upload", action="store_true", help="create/update the Space (needs HF_TOKEN)")
    ap.add_argument("--cors", help="web origin(s) for SVITLO_CORS_ORIGINS, comma-separated")
    ap.add_argument("--keep", help="also keep a copy of the assembled folder here")
    args = ap.parse_args()
    if "/" not in args.space:
        sys.exit("--space must look like OWNER/NAME")

    with tempfile.TemporaryDirectory(prefix="svitlo-space-") as tmp:
        stage = Path(tmp)
        assemble(stage)
        files = [p for p in stage.rglob("*") if p.is_file()]
        size_mb = sum(p.stat().st_size for p in files) / 1e6
        print(f"Assembled {len(files)} files, {size_mb:.1f} MB")
        if args.keep:
            shutil.copytree(stage, args.keep, dirs_exist_ok=True)
            print("Copy kept in", args.keep)
        if not args.upload:
            print("Dry run. Add --upload to publish.")
            return

        env = read_env_file()
        token = os.environ.get("HF_TOKEN") or env.get("HF_TOKEN")
        if not token:
            sys.exit("HF_TOKEN not found: put a write token into .env as HF_TOKEN=...")
        from huggingface_hub import HfApi

        api = HfApi(token=token)
        api.create_repo(args.space, repo_type="space", space_sdk="docker", exist_ok=True, private=False)
        for key in SECRET_KEYS:
            if env.get(key):
                api.add_space_secret(args.space, key, env[key])
                print("secret set:", key)
        if args.cors:
            api.add_space_variable(args.space, "SVITLO_CORS_ORIGINS", args.cors)
            print("variable set: SVITLO_CORS_ORIGINS =", args.cors)
        api.upload_folder(
            folder_path=str(stage),
            repo_id=args.space,
            repo_type="space",
            commit_message="Deploy Svitlo-Planer server",
            delete_patterns=["server/**", "ml/**"],
        )
    print("Space page:", f"https://huggingface.co/spaces/{args.space}")
    print("API address:", space_host(args.space))
    print("Check after the build finishes:", space_host(args.space) + "/v1/health")


if __name__ == "__main__":
    main()
