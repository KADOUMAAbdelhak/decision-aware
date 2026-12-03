"""Common forecaster interface.

``fit(train_view, val_view, config, seed)`` receives only the training block (``train_view``,
truncated at the end of the train block) and, for early stopping / tuning, the validation view
(truncated at the end of the validation block). ``predict(history, origins, leads)`` receives
a view truncated right after the last origin and must use, for each origin ``o``, only grid
indices ``<= o``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

import numpy as np
import pandas as pd

from decision_aware.models.data import SeriesView


class Forecaster(ABC):
    name: ClassVar[str]
    deterministic: ClassVar[bool] = True

    def __init__(self) -> None:
        self.chosen: dict[str, Any] = {}
        self.info: dict[str, Any] = {}
        self.device = "cpu"

    @abstractmethod
    def fit(
        self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int
    ) -> Forecaster: ...

    @abstractmethod
    def predict_array(
        self, history: SeriesView, origins: np.ndarray, leads: list[int]
    ) -> np.ndarray:
        """(n_origins, n_leads, n_nodes) point forecasts."""

    def predict(self, history: SeriesView, origins: np.ndarray, leads: list[int]) -> pd.DataFrame:
        arr = self.predict_array(history, np.asarray(origins, dtype=np.int64), leads)
        return to_frame(arr, history, origins, leads)


def to_frame(
    arr: np.ndarray, view: SeriesView, origins: np.ndarray, leads: list[int]
) -> pd.DataFrame:
    o = np.asarray(origins, dtype=np.int64)
    n_o, n_l, n_n = arr.shape
    if (n_o, n_l, n_n) != (o.size, len(leads), view.n_nodes):
        raise ValueError(
            f"forecast array shape {arr.shape} != {(o.size, len(leads), view.n_nodes)}"
        )
    oi, li, ni = np.meshgrid(np.arange(n_o), np.arange(n_l), np.arange(n_n), indexing="ij")
    return pd.DataFrame(
        {
            "node_id": np.asarray(view.nodes, dtype=object)[ni.ravel()],
            "level": np.asarray(view.levels, dtype=object)[ni.ravel()],
            "origin_idx": o[oi.ravel()],
            "origin_ts": view.t[o][oi.ravel()],
            "lead": np.asarray(leads, dtype=np.int64)[li.ravel()],
            "y_hat": arr.reshape(-1).astype("float64"),
        }
    )


def val_mae(pred: np.ndarray, target: np.ndarray) -> float:
    """Validation MAE averaged over leads and nodes (pre-registration §6 tuning criterion)."""
    err = np.abs(pred - target)
    return float(np.nanmean(np.nanmean(err, axis=0)))
