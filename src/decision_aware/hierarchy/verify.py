"""Aggregation-identity verification and core-count derivation.

All checks report raw error magnitudes; pass/fail is only a convenience flag against a
stated tolerance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.hierarchy.spec import HierarchySpec


@dataclass
class IdentityResult:
    node: str
    level: str
    n_timestamps: int
    max_abs: float
    mean_abs: float
    p99_abs: float
    max_rel: float
    mean_rel: float
    tolerance_abs: float
    passes: bool

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def identity_errors(
    values: pd.DataFrame,
    spec: HierarchySpec,
    tolerance_abs: float = 1e-6,
    rel_floor: float = 1e-12,
) -> list[IdentityResult]:
    """Compare each aggregate node's *measured* series with the sum of its bottoms.

    ``values`` has one column per S row label (``node`` names, unique across levels) and one
    row per aligned timestamp; rows with any NaN are dropped (no imputation).
    """
    S = spec.summing_matrix()
    nodes = [n for _, n in S.index]
    if len(set(nodes)) != len(nodes):
        raise ValueError("node names must be unique across levels")
    aligned = values[nodes].dropna(how="any")
    B = aligned[spec.bottoms].to_numpy(dtype="float64")
    out: list[IdentityResult] = []
    for (lvl, node), row in S.iterrows():
        if lvl == spec.bottom_level:
            continue
        agg = B @ row.to_numpy(dtype="float64")
        meas = aligned[node].to_numpy(dtype="float64")
        err = np.abs(meas - agg)
        rel = err / np.maximum(np.abs(meas), rel_floor)
        n = int(err.size)
        out.append(
            IdentityResult(
                node=node,
                level=lvl,
                n_timestamps=n,
                max_abs=float(err.max()) if n else float("nan"),
                mean_abs=float(err.mean()) if n else float("nan"),
                p99_abs=float(np.percentile(err, 99)) if n else float("nan"),
                max_rel=float(rel.max()) if n else float("nan"),
                mean_rel=float(rel.mean()) if n else float("nan"),
                tolerance_abs=tolerance_abs,
                passes=bool(n and err.max() <= tolerance_abs),
            )
        )
    return out


def aggregate_nan_safe(bottoms: np.ndarray, S: np.ndarray) -> np.ndarray:
    """``bottoms @ S.T`` where a node is NaN iff one of **its own** children is NaN.

    A plain matmul propagates NaN to every node (0 × NaN = NaN), which would blank a
    machine's own series whenever any other machine is missing (Phase-1 bug, D-020).
    """
    b = np.asarray(bottoms, dtype="float64")
    S = np.asarray(S, dtype="float64")
    miss = ~np.isfinite(b)
    out = np.where(miss, 0.0, b) @ S.T
    out[(miss.astype("float64") @ (S.T != 0).astype("float64")) > 0] = np.nan
    return out


def coherent_from_bottoms(bottoms: pd.DataFrame, spec: HierarchySpec) -> pd.DataFrame:
    """All node series obtained as ``S @ bottoms`` (used for constructed hierarchies)."""
    S = spec.summing_matrix()
    arr = aggregate_nan_safe(bottoms[spec.bottoms].to_numpy(dtype="float64"), S.to_numpy())
    return pd.DataFrame(arr, index=bottoms.index, columns=[n for _, n in S.index])


# --- core counts ---------------------------------------------------------------------------


def count_core_columns(columns: list[str], host_of: dict[str, str]) -> dict[str, int]:
    """Number of per-core columns per host, given a column -> host map."""
    counts: dict[str, int] = {}
    for c in columns:
        h = host_of.get(c)
        if h is not None:
            counts[h] = counts.get(h, 0) + 1
    return counts


def mean_core_vs_machine(per_core: pd.DataFrame, machine: pd.Series) -> dict[str, float]:
    """Error between the mean of a host's per-core utilisations and its machine-level series."""
    df = pd.concat([per_core.mean(axis=1).rename("mean_core"), machine.rename("m")], axis=1)
    df = df.dropna()
    err = (df["mean_core"] - df["m"]).abs()
    return {
        "n": len(df),
        "max_abs": float(err.max()) if len(df) else float("nan"),
        "mean_abs": float(err.mean()) if len(df) else float("nan"),
        "p99_abs": float(err.quantile(0.99)) if len(df) else float("nan"),
        "corr": float(df["mean_core"].corr(df["m"])) if len(df) > 2 else float("nan"),
    }


def weighted_cluster_error(
    machine_util: pd.DataFrame, cores: dict[str, int], cluster_util: pd.Series
) -> dict[str, float]:
    """Error of ``Σ c_i u_i / Σ c_i`` against the measured cluster utilisation."""
    cols = list(cores)
    c = np.array([cores[k] for k in cols], dtype="float64")
    df = pd.concat([machine_util[cols], cluster_util.rename("__cluster")], axis=1).dropna()
    pred = df[cols].to_numpy() @ c / c.sum()
    err = np.abs(df["__cluster"].to_numpy() - pred)
    return {
        "n": len(df),
        "max_abs": float(err.max()) if len(df) else float("nan"),
        "mean_abs": float(err.mean()) if len(df) else float("nan"),
        "p99_abs": float(np.percentile(err, 99)) if len(df) else float("nan"),
    }


def best_core_assignment(
    machine_util: pd.DataFrame,
    cluster_util: pd.Series,
    candidates: list[dict[str, int]],
) -> list[tuple[dict[str, int], dict[str, float]]]:
    """Rank candidate core-count assignments by weighted-identity mean absolute error."""
    scored = [(c, weighted_cluster_error(machine_util, c, cluster_util)) for c in candidates]
    return sorted(scored, key=lambda t: t[1]["mean_abs"])
