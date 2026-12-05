"""Content-addressed evaluation cache (amendment v1.1 C11).

A cached result is reused only if the SHA-256 of **every input artefact** and the evaluation
code version match the stamp written next to it. Configuration hashes or timestamps alone are
not enough: Phase 2 found a stale-cache defect when a partition was re-run (D-028 follow-up).
Every evaluation output gets a manifest with its own content hash and its inputs' hashes.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from decision_aware.manifest import git_state, sha256_bytes, sha256_file

# bump whenever metric code changes what a cached result would contain
EVAL_CODE_VERSION = "3.0"


def input_key(inputs: Sequence[Path], extra: dict[str, Any] | None = None) -> str:
    payload = {
        "code": EVAL_CODE_VERSION,
        "inputs": [sha256_file(p) for p in inputs],
        "extra": extra or {},
    }
    return sha256_bytes(json.dumps(payload, sort_keys=True, default=str).encode())


def cached(
    stem: Path,
    inputs: Sequence[Path],
    compute: Callable[[], dict[str, pd.DataFrame]],
    keys: Sequence[str],
    extra: dict[str, Any] | None = None,
    force: bool = False,
) -> tuple[dict[str, pd.DataFrame], bool]:
    """Return (frames, hit). Frames are stored as ``<stem>__<key>.parquet`` with a ``.key``
    stamp holding the input key."""
    k = input_key(inputs, extra)
    paths = {name: stem.parent / f"{stem.name}__{name}.parquet" for name in keys}
    stamp = stem.parent / f"{stem.name}.key"
    if (
        not force
        and stamp.exists()
        and stamp.read_text() == k
        and all(p.exists() for p in paths.values())
    ):
        return {n: pd.read_parquet(p) for n, p in paths.items()}, True
    res = compute()
    stem.parent.mkdir(parents=True, exist_ok=True)
    for n, p in paths.items():
        res[n].to_parquet(p)
    stamp.write_text(k)
    return {n: res[n] for n in keys}, False


def write_output(df: pd.DataFrame, path: Path, inputs: dict[str, str]) -> dict[str, Any]:
    """Write an evaluation output and its manifest (content hash + input hashes)."""
    df.to_parquet(path)
    commit, dirty = git_state()
    man = {
        "output": path.name,
        "sha256": sha256_file(path),
        "rows": len(df),
        "eval_code_version": EVAL_CODE_VERSION,
        "inputs_sha256": inputs,
        "git_commit": commit,
        "git_dirty": dirty,
        "written_utc": datetime.now(UTC).isoformat(),
    }
    path.with_suffix(".manifest.json").write_text(json.dumps(man, indent=2, sort_keys=True))
    return man
