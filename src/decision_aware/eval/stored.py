"""Read-only access to the stored evaluation outputs, with a record of every file read and its
SHA-256 (used by the smoke reproduction and by the local paper tooling)."""

from __future__ import annotations

import hashlib
from functools import cache
from pathlib import Path

import pandas as pd

from decision_aware.eval.phase3 import eval_dir

READ: dict[str, str] = {}  # file name → sha256, filled as files are read


@cache
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def path(name: str) -> Path:
    return eval_dir() / f"{name}.parquet"


@cache
def _read(name: str, columns: tuple[str, ...] | None) -> pd.DataFrame:
    return pd.read_parquet(path(name), columns=list(columns) if columns else None)


def load(name: str, columns: list[str] | None = None) -> pd.DataFrame:
    """Read ``<eval_dir>/<name>.parquet`` (e.g. ``phase4_dm``); record its hash."""
    p = path(name)
    READ[p.name] = sha256(p)
    return _read(name, tuple(columns) if columns else None).copy()


def reset() -> None:
    READ.clear()


def snapshot() -> dict[str, str]:
    return dict(sorted(READ.items()))
