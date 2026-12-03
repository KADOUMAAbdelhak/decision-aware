"""Persistence and seasonal naive."""

from __future__ import annotations

from typing import Any

import numpy as np

from decision_aware.models.base import Forecaster
from decision_aware.models.data import SeriesView


class Persistence(Forecaster):
    name = "persistence"

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        v = history.x[origins]  # (n_o, N)
        if not np.isfinite(v).all():
            raise ValueError("persistence: non-finite input at an origin")
        return np.repeat(v[:, None, :], len(leads), axis=1)


class SeasonalNaive(Forecaster):
    """ŷ_{t+h} = y_{t+h-P}, P = 1 day (D2 CPU only)."""

    name = "snaive"

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        if not train.season:
            raise ValueError("seasonal naive is pre-registered for D2 CPU only")
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        P = history.season
        assert P is not None and max(leads) < P
        idx = origins[:, None] + np.asarray(leads)[None, :] - P  # all <= origin - 1
        if (idx < 0).any():
            raise ValueError("seasonal naive: origin with less than one day of history")
        out = history.x[idx]
        if not np.isfinite(out).all():
            raise ValueError("seasonal naive: seasonal value unavailable")
        return out
