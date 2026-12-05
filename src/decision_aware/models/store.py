"""Forecast store: Parquet partitions on the data root with a sidecar run manifest.

``artifacts/forecasts/dataset=<ds>/metric=<m>/model=<x>/variant=<v>/fold=<k>/seed=<s>/part.parquet``
columns: node_id, level, origin_idx, origin_ts, lead, split∈{val,test}, y_hat, y_true.

``variant`` is the pre-registration version a run was produced under (amendment v1.1, D-029):
``prereg_v1.0`` (every Phase 2 run) and ``prereg_v1.1`` (re-runs of the cells that triggered
an A2 rule). The primary base forecast of a cell is v1.1 where it exists, else v1.0.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.settings import data_paths

COLUMNS = ["node_id", "level", "origin_idx", "origin_ts", "lead", "split", "y_hat", "y_true"]


def forecasts_root() -> Path:
    return data_paths().artifacts / "forecasts"


V10 = "prereg_v1.0"
V11 = "prereg_v1.1"
VARIANTS = (V10, V11)


def partition_dir(
    ds: str, metric: str, model: str, fold: int, seed: int, variant: str = V10
) -> Path:
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    return (
        forecasts_root()
        / f"dataset={ds}"
        / f"metric={metric}"
        / f"model={model}"
        / f"variant={variant}"
        / f"fold={fold}"
        / f"seed={seed}"
    )


def migrate_to_variants(root: Path | None = None) -> int:
    """One-off, idempotent: move pre-v1.1 ``model=<x>/fold=<k>`` directories under
    ``model=<x>/variant=prereg_v1.0/``. Renames on one volume; contents untouched."""
    root = root or forecasts_root()
    n = 0
    for fold_dir in sorted(root.glob("dataset=*/metric=*/model=*/fold=*")):
        dest = fold_dir.parent / f"variant={V10}" / fold_dir.name
        if dest.exists():
            raise FileExistsError(dest)
        dest.parent.mkdir(exist_ok=True)
        fold_dir.rename(dest)
        n += 1
    return n


def manifest_path(d: Path) -> Path:
    return d / "manifest.json"


def is_done(d: Path, config_hash: str) -> bool:
    mp = manifest_path(d)
    if not (mp.exists() and (d / "part.parquet").exists()):
        return False
    m = json.loads(mp.read_text())
    return m.get("status") == "ok" and m.get("config_hash") == config_hash


def write_partition(d: Path, df: pd.DataFrame, manifest: dict[str, Any]) -> None:
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "part.parquet.tmp"
    df[COLUMNS].to_parquet(tmp, index=False)
    tmp.replace(d / "part.parquet")
    manifest_path(d).write_text(json.dumps(manifest, indent=2, default=_json_default))


def _json_default(o: Any) -> Any:
    if isinstance(o, np.integer | np.floating):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def read_partition(
    ds: str, metric: str, model: str, fold: int, seed: int, variant: str = V10
) -> pd.DataFrame:
    return pd.read_parquet(partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet")


def read_manifest(
    ds: str, metric: str, model: str, fold: int, seed: int, variant: str = V10
) -> dict[str, Any]:
    d = partition_dir(ds, metric, model, fold, seed, variant)
    return json.loads(manifest_path(d).read_text())
