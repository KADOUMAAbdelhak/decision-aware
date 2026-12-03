"""Chronos-Bolt zero-shot (median of the quantile forecast as point forecast)."""

from __future__ import annotations

import os
from typing import Any

import numpy as np

from decision_aware.models.base import Forecaster
from decision_aware.models.data import SeriesView
from decision_aware.settings import data_paths

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")


class ChronosBolt(Forecaster):
    name = "chronos_bolt_small"
    repo = "amazon/chronos-bolt-small"
    revision = "772f3d25d38aec6d914c8949dab4462e2d46f5d8"  # pinned HF commit (Apache-2.0)
    context = 512
    batch = 1024

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        import torch
        from chronos import BaseChronosPipeline

        os.environ.setdefault("HF_HOME", str(data_paths().artifacts / "hf"))
        self.device = config.get("device") or (
            "mps" if torch.backends.mps.is_available() else "cpu"
        )
        self.pipe = BaseChronosPipeline.from_pretrained(
            self.repo, revision=self.revision, device_map=self.device, torch_dtype=torch.float32
        )
        self.chosen = {
            "model": self.repo,
            "revision": self.revision,
            "context": self.context,
            "point": "median",
        }
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        import torch

        C, H = self.context, max(leads)
        li = np.asarray(leads) - 1
        N = history.n_nodes
        oo = np.repeat(origins, N)
        jj = np.tile(np.arange(N), origins.size)
        if (oo - C + 1).min() < 0:
            raise ValueError("Chronos: context does not fit at some origin")
        res = np.empty((oo.size, len(leads)))
        for k in range(0, oo.size, self.batch):
            o, j = oo[k : k + self.batch], jj[k : k + self.batch]
            ctx = history.x[o[:, None] + np.arange(-C + 1, 1)[None, :], j[:, None]]
            q, _mean = self.pipe.predict_quantiles(
                torch.as_tensor(ctx, dtype=torch.float32),
                prediction_length=H,
                quantile_levels=[0.5],
            )
            res[k : k + self.batch] = q[:, :, 0].float().cpu().numpy()[:, li]
        out = res.reshape(origins.size, N, len(leads)).transpose(0, 2, 1)
        if not np.isfinite(out).all():
            raise FloatingPointError("Chronos produced non-finite forecasts")
        return out
