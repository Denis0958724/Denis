"""Small shared helpers: seeding, config loading, run directories, GPU lock, JSON logging."""
from __future__ import annotations

import json
import os
import random
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

ML_DIR = Path(__file__).resolve().parents[1]
ROOT = ML_DIR.parent
LOCK = ROOT / "locks" / "gpu.lock"
AGENT_ID = os.environ.get("SVITLO_AGENT_ID", "opencode-r5t9")  # who holds locks/gpu.lock


def seed_everything(seed: int) -> None:
    import torch
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)


def load_config(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_dir(name: str) -> Path:
    d = ML_DIR / "runs" / f"{name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    d.mkdir(parents=True, exist_ok=True)
    return d


class JsonLog:
    def __init__(self, path: Path):
        self.path = path

    def __call__(self, **kw) -> None:
        kw.setdefault("t", round(time.time(), 1))
        line = json.dumps(kw, ensure_ascii=False)
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


@contextmanager
def gpu_lock(task: str, wait_s: int = 0):
    """Exclusive GPU use across agents (DECISIONS D-006). Creates locks/gpu.lock atomically."""
    LOCK.parent.mkdir(exist_ok=True)
    deadline = time.time() + wait_s
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if time.time() >= deadline:
                owner = LOCK.read_text(encoding="utf-8", errors="replace").strip()
                raise RuntimeError(f"GPU is locked: {owner}") from None
            time.sleep(15)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f"{AGENT_ID} {datetime.now().strftime('%Y-%m-%d %H:%M')} {task}\n")
    try:
        yield
    finally:
        try:
            LOCK.unlink()
        except FileNotFoundError:
            pass
