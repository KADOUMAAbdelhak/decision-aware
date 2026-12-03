"""Data views handed to forecasters.

A :class:`SeriesView` is a (time × node) panel **truncated** at ``end`` (exclusive): values at
grid indices ``>= end`` are not present in the arrays at all, so a wrapper physically cannot
read beyond what it may see. Inputs ``x`` are forward-filled per node by at most
``ffill_max`` steps (pre-registration §3); targets come from the raw ``y`` and are never
filled.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.config import load_splits
from decision_aware.data.common import load_panels, processed_dir
from decision_aware.hierarchy.spec import HierarchySpec
from decision_aware.splits.folds import grid_segments

DAY = 86400.0


def ffill_limited_2d(y: np.ndarray, max_steps: int) -> np.ndarray:
    """Column-wise forward fill of NaNs, at most ``max_steps`` consecutive positions."""
    return pd.DataFrame(y).ffill(limit=max_steps).to_numpy(dtype="float64")


@dataclass
class SeriesView:
    dataset: str
    metric: str
    t: np.ndarray  # (T,) grid times, epoch seconds
    y: np.ndarray  # (T, N) raw values, NaN = unobserved (targets)
    x: np.ndarray  # (T, N) inputs, ffilled <= ffill_max steps
    seg: np.ndarray  # (T,) joint gap-segment id (-1 inside long gaps)
    nodes: list[str]
    levels: list[str]  # level name per node
    dt: float
    feature_context: int  # L (60 min of steps)
    season: int | None  # seasonal period in steps (D2 CPU only) else None
    origins: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int64))
    block: tuple[int, int] = (0, 0)  # [start, end) of the block this view scores/trains on

    @property
    def end(self) -> int:
        return int(self.y.shape[0])

    @property
    def n_nodes(self) -> int:
        return len(self.nodes)

    def select(self, idx: list[int] | np.ndarray) -> SeriesView:
        """View restricted to a subset of nodes (benchmarks, per-node checks)."""
        idx = [int(i) for i in np.asarray(idx)]
        w = self.truncated(self.end, self.origins, self.block)
        w.y, w.x = w.y[:, idx], w.x[:, idx]
        w.nodes = [self.nodes[i] for i in idx]
        w.levels = [self.levels[i] for i in idx]
        return w

    def truncated(
        self, end: int, origins: np.ndarray | None = None, block: tuple[int, int] | None = None
    ) -> SeriesView:
        end = int(end)
        return SeriesView(
            dataset=self.dataset,
            metric=self.metric,
            t=self.t[:end].copy(),
            y=self.y[:end].copy(),
            x=self.x[:end].copy(),
            seg=self.seg[:end].copy(),
            nodes=list(self.nodes),
            levels=list(self.levels),
            dt=self.dt,
            feature_context=self.feature_context,
            season=self.season,
            origins=np.asarray(origins if origins is not None else np.zeros(0), dtype=np.int64),
            block=block if block is not None else (0, end),
        )


@dataclass
class FoldData:
    """Everything one (dataset, metric, fold) run needs, with views cut at the right places."""

    full: SeriesView
    spec: HierarchySpec
    fold: dict[str, Any]
    leads: list[int]
    context: int  # origin context (512)
    splits_sha: str

    @cached_property
    def train(self) -> SeriesView:
        tr = self.fold["train"]
        return self.full.truncated(
            tr["end_idx_exclusive"],
            np.asarray(tr["origins_idx"]),
            (tr["start_idx"], tr["end_idx_exclusive"]),
        )

    @cached_property
    def val(self) -> SeriesView:
        """Data up to the end of the validation block (for early stopping / tuning)."""
        va = self.fold["val"]
        return self.full.truncated(
            va["end_idx_exclusive"],
            np.asarray(va["origins_idx"]),
            (va["start_idx"], va["end_idx_exclusive"]),
        )

    def history_for(self, split: str) -> SeriesView:
        """History for prediction at the ``split`` origins, cut right after the last origin:
        nothing after the last forecast time is present."""
        b = self.fold[split]
        o = np.asarray(b["origins_idx"], dtype=np.int64)
        return self.full.truncated(int(o.max()) + 1, o, (b["start_idx"], b["end_idx_exclusive"]))

    def targets(self, split: str) -> np.ndarray:
        """(n_origins, n_leads, N) raw targets (scoring only; never given to a model)."""
        o = np.asarray(self.fold[split]["origins_idx"], dtype=np.int64)
        idx = o[:, None] + np.asarray(self.leads)[None, :]
        return self.full.y[idx]


def level_of_nodes(spec: HierarchySpec) -> tuple[list[str], list[str]]:
    pairs = spec.nodes()
    return [n for _, n in pairs], [lvl for lvl, _ in pairs]


def load_fold(dataset: str, metric: str, k: int) -> FoldData:
    from decision_aware.manifest import sha256_file

    panels = load_panels(dataset)
    panel, spec = panels[metric]
    sp_path = processed_dir(dataset) / "splits.json"
    sp = json.loads(sp_path.read_text())
    params = sp["params"]
    nodes, levels = level_of_nodes(spec)
    y = panel[nodes].to_numpy(dtype="float64")
    # joint observation mask over ALL metrics (same as the split builder)
    obs = np.ones(y.shape[0], dtype=bool)
    for p2, s2 in panels.values():
        n2 = [n for _, n in s2.nodes()]
        obs &= np.isfinite(p2[n2].to_numpy(dtype="float64")).all(axis=1)
    seg = grid_segments(obs, params["max_missing_run"])
    sc = load_splits()
    x = ffill_limited_2d(y, sc.ffill_max_steps_inputs)
    t = panel["t"].to_numpy(dtype="float64")
    dt = float(t[1] - t[0])
    season = round(DAY / dt) if (dataset, metric) == ("alibaba2018", "cpu") else None
    full = SeriesView(
        dataset=dataset,
        metric=metric,
        t=t,
        y=y,
        x=x,
        seg=seg,
        nodes=nodes,
        levels=levels,
        dt=dt,
        feature_context=int(params["feature_context"]),
        season=season,
    )
    fold = next(f for f in sp["folds"] if f["k"] == k)
    leads = sorted(set(int(v) for v in sp["leads_steps"].values()))
    return FoldData(
        full=full,
        spec=spec,
        fold=fold,
        leads=leads,
        context=int(sp["context_steps"]),
        splits_sha=sha256_file(sp_path),
    )


def n_folds(dataset: str) -> int:
    sp = json.loads((processed_dir(dataset) / "splits.json").read_text())
    return len(sp["folds"])


def metrics_of(dataset: str) -> list[str]:
    sp = json.loads((processed_dir(dataset) / "splits.json").read_text())
    return list(sp["metrics"])
