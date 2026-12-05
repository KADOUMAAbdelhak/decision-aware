"""Run one forecast partition (dataset × metric × model × fold × seed), resumably."""

from __future__ import annotations

import json
import platform
import resource
import sys
import time
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from rich.console import Console

from decision_aware.manifest import (
    REPO_ROOT,
    git_state,
    package_versions,
    sha256_bytes,
    sha256_file,
)
from decision_aware.models.data import FoldData, load_fold
from decision_aware.models.registry import family_config, model_classes, models_config
from decision_aware.models.store import V10, is_done, partition_dir, write_partition
from decision_aware.settings import data_paths

console = Console()


def config_hash(
    fd: FoldData, model: str, cfg: dict[str, Any], seed: int, variant: str = V10
) -> str:
    panel = data_paths().processed / fd.full.dataset / f"panel_{fd.full.metric}.parquet"
    payload = {
        "model": model,
        "config": cfg,
        "seed": seed,
        "fold": fd.fold["k"],
        "splits_sha256": fd.splits_sha,
        "panel_sha256": sha256_file(panel),
        "store_version": models_config()["store_version"],
    }
    if variant != V10:  # v1.0 hashes stay valid after the variant level was added (D-029)
        payload["variant"] = variant
    return sha256_bytes(json.dumps(payload, sort_keys=True, default=str).encode())


def peak_rss_mb() -> dict[str, float]:
    div = 1 if platform.system() == "Darwin" else 1024  # macOS: bytes; Linux: KiB
    return {
        "self": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1.0 / div / 2**20,
        "children": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1.0 / div / 2**20,
    }


def forecast_frame(fd: FoldData, mdl: Any, split: str) -> tuple[pd.DataFrame, float]:
    hist = fd.history_for(split)
    t0 = time.time()
    df = mdl.predict(hist, hist.origins, fd.leads)
    dt = time.time() - t0
    tgt = fd.targets(split)  # (n_o, n_l, N), same order as to_frame
    df["y_true"] = tgt.reshape(-1)
    df["split"] = split
    return df, dt


def check_frame(df: pd.DataFrame, fd: FoldData) -> None:
    n_exp = 0
    for split in ("val", "test"):
        n_o = len(fd.fold[split]["origins_idx"])
        n_exp += n_o * len(fd.leads) * fd.full.n_nodes
    if len(df) != n_exp:
        raise RuntimeError(f"coverage: {len(df)} rows, expected {n_exp}")
    if df.duplicated(["split", "node_id", "origin_idx", "lead"]).any():
        raise RuntimeError("coverage: duplicate (split, node, origin, lead)")
    if not np.isfinite(df["y_hat"].to_numpy()).all():
        raise RuntimeError("NaN/inf in y_hat")
    if not np.isfinite(df["y_true"].to_numpy()).all():
        raise RuntimeError("NaN in y_true (target outside the common origin set?)")


def run_partition(
    ds: str,
    metric: str,
    model: str,
    fold: int,
    seed: int,
    *,
    force: bool = False,
    allow_dirty: bool = False,
    overrides: dict[str, Any] | None = None,
    fd: FoldData | None = None,
    write: bool = True,
    variant: str = V10,
) -> dict[str, Any]:
    fd = fd or load_fold(ds, metric, fold)
    cfg = family_config(model, fd.full.dt, fd.leads, ds, metric, variant)
    cfg.update(overrides or {})
    h = config_hash(
        fd, model, {k: v for k, v in cfg.items() if k not in ("n_jobs",)}, seed, variant
    )
    d = partition_dir(ds, metric, model, fold, seed, variant)
    if write and not force and is_done(d, h):
        return {"skipped": True, "dir": str(d)}
    commit, dirty = git_state()
    if write and dirty and not allow_dirty:
        raise RuntimeError("forecast runs are claim-generating: commit first or --allow-dirty")
    cls = model_classes()[model]
    mdl = cls()
    started = datetime.now(UTC).isoformat()
    t0 = time.time()
    mdl.fit(fd.train, fd.val, cfg, seed)
    t_fit = time.time() - t0
    dfs, t_pred = [], 0.0
    for split in ("val", "test"):
        df, tp = forecast_frame(fd, mdl, split)
        dfs.append(df)
        t_pred += tp
    out = pd.concat(dfs, ignore_index=True)
    check_frame(out, fd)
    lock = REPO_ROOT / "uv.lock"
    man = {
        "status": "ok",
        "dataset": ds,
        "metric": metric,
        "model": model,
        "fold": fold,
        "seed": seed,
        "variant": variant,
        "config_hash": h,
        "config": cfg,
        "chosen": mdl.chosen,
        "info": mdl.info,
        "deterministic": cls.deterministic,
        "device": getattr(mdl, "device", "cpu"),
        "train_seconds": t_fit,
        "predict_seconds": t_pred,
        "peak_rss_mb": peak_rss_mb(),
        "rows": len(out),
        "n_origins": {s: len(fd.fold[s]["origins_idx"]) for s in ("val", "test")},
        "started_utc": started,
        "finished_utc": datetime.now(UTC).isoformat(),
        "git_commit": commit,
        "git_dirty": dirty,
        "allow_dirty": allow_dirty,
        "uv_lock_sha256": sha256_file(lock) if lock.exists() else None,
        "splits_sha256": fd.splits_sha,
        "packages": package_versions(),
        "python": sys.version.split()[0],
    }
    if write:
        write_partition(d, out, man)
    man["frame"] = out
    return man
