"""DLinear, PatchTST, iTransformer: neuralforecast 3.x model modules (library-default sizes and
learning rates) driven by the study's own window sampler, early stopping and batch inference.

Why not ``NeuralForecast.fit``: it cannot (i) train on the outer-train block while early-
stopping on a separate validation block, (ii) forecast at thousands of arbitrary origins
cheaply, or (iii) keep gap segments separate. The modules' ``forward(windows_batch)`` is used
unchanged.

Normalisation: each input window is standardised by its own mean and scale
(scale = std + 1e-4·|mean| + 1e-8); targets use the window's statistics; loss = MAE on that
normalised scale (masked where the target is unobserved); outputs de-normalised.
"""

from __future__ import annotations

import copy
import inspect
import os
import time
from typing import Any, ClassVar

import numpy as np

from decision_aware.models.base import Forecaster, val_mae
from decision_aware.models.data import SeriesView

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

MAX_STEPS = 2000  # v1.0 cap; amendment v1.1 raises it per cell via config["max_steps"]
VAL_EVERY = 100
PATIENCE = 10
VAL_ES_MAX_ORIGINS = 400  # early-stopping checks use <= 400 evenly spaced val origins


def _torch():
    import sys

    import torch

    if "lightgbm" in sys.modules and torch.get_num_threads() != 1:
        # LightGBM and torch ship separate libomp runtimes on macOS; once LightGBM's runtime is
        # active, multi-threaded torch CPU ops deadlock. Production runs use one family per
        # process; this guard only matters when both are loaded in one process (tests).
        torch.set_num_threads(1)
    return torch


def pick_device(pref: str | None = None) -> str:
    torch = _torch()
    if pref:
        return pref
    return "mps" if torch.backends.mps.is_available() else "cpu"


def valid_window_origins(view: SeriesView, L: int, H: int, lo: int, hi: int) -> np.ndarray:
    """Origins o in [lo, hi) whose input [o-L+1, o] and targets up to o+H lie in one gap
    segment and inside [0, view.end)."""
    o = np.arange(max(lo, L - 1), min(hi, view.end - H))
    seg = view.seg
    ok = (seg[o] >= 0) & (seg[o - L + 1] == seg[o]) & (seg[o + H] == seg[o])
    fin = np.isfinite(view.x).all(axis=1)
    csum = np.concatenate([[0], np.cumsum(~fin)])
    o = o[ok]
    return o[(csum[o + 1] - csum[o - L + 1]) == 0]


def _norm(win: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """win (..., L) -> (loc, scale) over the last axis."""
    loc = win.mean(-1)
    scale = win.std(-1) + 1e-4 * np.abs(loc) + 1e-8
    return loc, scale


class NeuralForecaster(Forecaster):
    deterministic = False
    model_cls_name: ClassVar[str]
    multivariate: ClassVar[bool] = False
    batch_windows: ClassVar[int] = 1024
    # architecture overrides of the library defaults, from configs/models.yaml
    # (prereg v1.0 §6: forced size reductions are logged; PatchTST D-025)
    size_overrides: ClassVar[dict[str, Any]] = {}

    def _make(self, L: int, H: int, n_series: int, seed: int):
        import neuralforecast.models as nfm

        cls = getattr(nfm, self.model_cls_name)
        kw: dict[str, Any] = {"h": H, "input_size": L, "random_seed": seed}
        if self.multivariate:
            kw["n_series"] = n_series
        kw.update(self.size_overrides)
        m = cls(**kw)
        lr = inspect.signature(cls.__init__).parameters["learning_rate"].default
        return m, float(lr)

    # ---- batches -------------------------------------------------------------------------
    def _batch(
        self, x: np.ndarray, y: np.ndarray, o: np.ndarray, j: np.ndarray | None, L: int, H: int
    ):
        """Univariate: pairs (o_k, j_k) -> insample (B, L), target (B, H).
        Multivariate (j None): insample (B, L, N), target (B, H, N)."""
        li = o[:, None] + np.arange(-L + 1, 1)[None, :]
        ti = o[:, None] + np.arange(1, H + 1)[None, :]
        if j is None:
            ins = x[li]  # (B, L, N)
            tgt = y[np.minimum(ti, y.shape[0] - 1)]  # (B, H, N)
            tgt = np.where(ti[..., None] < y.shape[0], tgt, np.nan)
            return ins, tgt
        ins = x[li, j[:, None]]
        tgt = y[np.minimum(ti, y.shape[0] - 1), j[:, None]]
        tgt = np.where(ti < y.shape[0], tgt, np.nan)
        return ins, tgt

    def _forward(self, model, ins: np.ndarray, device: str):
        """ins: (B, L) or (B, L, N) raw -> normalised forward -> (pred_norm, loc, scale)."""
        torch = _torch()
        if self.multivariate:
            loc, scale = _norm(np.moveaxis(ins, 1, -1))  # (B, N)
            z = (ins - loc[:, None, :]) / scale[:, None, :]
            zt = torch.as_tensor(z, dtype=torch.float32, device=device)
            out = model({"insample_y": zt})  # (B, H, N)
        else:
            loc, scale = _norm(ins)  # (B,)
            z = (ins - loc[:, None]) / scale[:, None]
            zt = torch.as_tensor(z[..., None], dtype=torch.float32, device=device)
            out = model({"insample_y": zt})[..., 0]  # (B, H)
        return out, loc, scale

    def _loss(self, out, tgt: np.ndarray, loc, scale, device: str):
        torch = _torch()
        if self.multivariate:
            zt = (tgt - loc[:, None, :]) / scale[:, None, :]
        else:
            zt = (tgt - loc[:, None]) / scale[:, None]
        mask = np.isfinite(zt)
        t = torch.as_tensor(np.where(mask, zt, 0.0), dtype=torch.float32, device=device)
        m = torch.as_tensor(mask, dtype=torch.float32, device=device)
        return (torch.abs(out - t) * m).sum() / m.sum().clamp(min=1.0)

    # ---- training ------------------------------------------------------------------------
    def _train_one(
        self,
        train: SeriesView,
        val: SeriesView,
        L: int,
        H: int,
        seed: int,
        device: str,
        max_steps: int = MAX_STEPS,
    ) -> tuple[Any, dict[str, Any]]:
        torch = _torch()
        torch.manual_seed(seed)
        rng = np.random.default_rng(seed)
        a, b = train.block
        tr_o = valid_window_origins(train, L, H, a, b)
        if tr_o.size == 0:
            raise RuntimeError(f"{self.name}: no training windows (L={L})")
        N = train.n_nodes
        model, lr = self._make(L, H, N, seed)
        model = model.to(device)
        opt = torch.optim.Adam(model.parameters(), lr=lr)
        vo = val.origins
        if vo.size > VAL_ES_MAX_ORIGINS:
            vo = vo[np.linspace(0, vo.size - 1, VAL_ES_MAX_ORIGINS).round().astype(int)]
        best = (np.inf, 0, None)
        bad = 0
        hist = []
        t0 = time.time()
        step = 0
        for step in range(1, max_steps + 1):
            model.train()
            if self.multivariate:
                o = rng.choice(tr_o, size=self.batch_windows)
                ins, tgt = self._batch(train.x, train.y, o, None, L, H)
            else:
                o = rng.choice(tr_o, size=self.batch_windows)
                j = rng.integers(0, N, size=self.batch_windows)
                ins, tgt = self._batch(train.x, train.y, o, j, L, H)
            out, loc, scale = self._forward(model, ins, device)
            loss = self._loss(out, tgt, loc, scale, device)
            if not torch.isfinite(loss):
                raise FloatingPointError(f"{self.name}: non-finite training loss on {device}")
            opt.zero_grad()
            loss.backward()
            opt.step()
            if step % VAL_EVERY == 0:
                vl = self._val_loss(model, val, vo, L, H, device)
                hist.append((step, float(loss.item()), vl))
                if vl < best[0]:
                    best = (vl, step, copy.deepcopy(model.state_dict()))
                    bad = 0
                else:
                    bad += 1
                    if bad >= PATIENCE:
                        break
        model.load_state_dict(best[2])
        info = {
            "best_step": best[1],
            "best_val_loss": best[0],
            "steps_run": step,
            "max_steps": max_steps,
            "train_windows": int(tr_o.size),
            "train_seconds": time.time() - t0,
            "val_curve": hist,
        }
        return model, info

    def _val_loss(self, model, val: SeriesView, vo: np.ndarray, L: int, H: int, device: str):
        torch = _torch()
        model.eval()
        losses, weights = [], []
        with torch.no_grad():
            if self.multivariate:
                for k in range(0, vo.size, 64):
                    ins, tgt = self._batch(val.x, val.y, vo[k : k + 64], None, L, H)
                    out, loc, scale = self._forward(model, ins, device)
                    losses.append(float(self._loss(out, tgt, loc, scale, device)))
                    weights.append(ins.shape[0])
            else:
                N = val.n_nodes
                oo = np.repeat(vo, N)
                jj = np.tile(np.arange(N), vo.size)
                for k in range(0, oo.size, 8192):
                    ins, tgt = self._batch(val.x, val.y, oo[k : k + 8192], jj[k : k + 8192], L, H)
                    out, loc, scale = self._forward(model, ins, device)
                    losses.append(float(self._loss(out, tgt, loc, scale, device)))
                    weights.append(ins.shape[0])
        return float(np.average(losses, weights=weights))

    def _predict(
        self, model, view: SeriesView, origins: np.ndarray, leads: list[int], L: int, device: str
    ) -> np.ndarray:
        torch = _torch()
        model.eval()
        li = np.asarray(leads) - 1
        N = view.n_nodes
        out = np.empty((origins.size, len(leads), N))
        with torch.no_grad():
            if self.multivariate:
                for k in range(0, origins.size, 64):
                    o = origins[k : k + 64]
                    ins = view.x[o[:, None] + np.arange(-L + 1, 1)[None, :]]
                    pred, loc, scale = self._forward(model, ins, device)
                    p = pred.float().cpu().numpy()
                    p = p * scale[:, None, :] + loc[:, None, :]
                    out[k : k + 64] = p[:, li, :]
            else:
                oo = np.repeat(origins, N)
                jj = np.tile(np.arange(N), origins.size)
                res = np.empty((oo.size, len(leads)))
                for k in range(0, oo.size, 8192):
                    o, j = oo[k : k + 8192], jj[k : k + 8192]
                    ins = view.x[o[:, None] + np.arange(-L + 1, 1)[None, :], j[:, None]]
                    pred, loc, scale = self._forward(model, ins, device)
                    p = pred.float().cpu().numpy() * scale[:, None] + loc[:, None]
                    res[k : k + 8192] = p[:, li]
                out = res.reshape(origins.size, N, len(leads)).transpose(0, 2, 1)
        return out

    # ---- interface -----------------------------------------------------------------------
    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        leads = config["leads"]
        H = max(leads)
        sizes = config["input_sizes"]  # steps, e.g. [60 min, 4 h]
        self.size_overrides = dict(config.get("architecture", {}))
        self.batch_windows = int(config.get("batch_windows", type(self).batch_windows))
        device = pick_device(config.get("device"))
        max_steps = int(config.get("max_steps", MAX_STEPS))
        scores, models, infos = {}, {}, {}
        o = val.origins
        T = np.stack([val.y[o + h] for h in leads], axis=1)
        for L in sizes:
            try:
                model, info = self._train_one(train, val, L, H, seed, device, max_steps)
                used = device
            except FloatingPointError:
                if device == "cpu":
                    raise
                model, info = self._train_one(train, val, L, H, seed, "cpu", max_steps)
                used = "cpu"
                info["mps_fallback"] = True
            P = self._predict(model, val, o, leads, L, used)
            if not np.isfinite(P).all():
                raise FloatingPointError(f"{self.name}: non-finite validation forecasts")
            scores[L] = val_mae(P, T)
            models[L], infos[L] = (model, used), info
        best = min(scores, key=lambda k: scores[k])
        self.model, self.device = models[best]
        self.L = best
        self.chosen = {"input_size": best}
        self.info = {
            "val_mae_grid": {str(k): v for k, v in scores.items()},
            "train": {
                str(k): {kk: vv for kk, vv in v.items() if kk != "val_curve"}
                for k, v in infos.items()
            },
            "val_curve": infos[best]["val_curve"],
            "n_params": int(sum(p.numel() for p in self.model.parameters())),
        }
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        out = self._predict(self.model, history, origins, leads, self.L, self.device)
        if not np.isfinite(out).all():
            raise FloatingPointError(f"{self.name}: non-finite forecasts")
        return out


class DLinear(NeuralForecaster):
    name = "dlinear"
    model_cls_name = "DLinear"


class PatchTST(NeuralForecaster):
    name = "patchtst"
    model_cls_name = "PatchTST"


class ITransformer(NeuralForecaster):
    name = "itransformer"
    model_cls_name = "iTransformer"
    multivariate = True
    batch_windows = 32
