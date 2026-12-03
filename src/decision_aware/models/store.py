"""Forecast store: Parquet partitions on the data root with a sidecar run manifest.

``artifacts/forecasts/dataset=<ds>/metric=<m>/model=<x>/fold=<k>/seed=<s>/part.parquet``
columns: node_id, level, origin_idx, origin_ts, lead, split∈{val,test}, y_hat, y_true.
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


def partition_dir(ds: str, metric: str, model: str, fold: int, seed: int) -> Path:
    return (
        forecasts_root()
        / f"dataset={ds}"
        / f"metric={metric}"
        / f"model={model}"
        / f"fold={fold}"
        / f"seed={seed}"
    )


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


def read_partition(ds: str, metric: str, model: str, fold: int, seed: int) -> pd.DataFrame:
    return pd.read_parquet(partition_dir(ds, metric, model, fold, seed) / "part.parquet")


def read_manifest(ds: str, metric: str, model: str, fold: int, seed: int) -> dict[str, Any]:
    return json.loads(manifest_path(partition_dir(ds, metric, model, fold, seed)).read_text())
