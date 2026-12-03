"""Direct (one model per lead) Ridge and LightGBM on Δ_h = y_{t+h} − y_t with lag features."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from joblib import Parallel, delayed

from decision_aware.models.base import Forecaster, val_mae
from decision_aware.models.data import SeriesView
from decision_aware.models.features import lag_features, train_rows


def _xy(view: SeriesView, j: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    i = train_rows(view, j, h)
    X = lag_features(view.x[:, j], i, view.feature_context, view.dt, view.season, h)
    return X, view.y[i + h, j] - view.x[i, j]


def _xo(view: SeriesView, j: int, origins: np.ndarray, h: int) -> np.ndarray:
    return lag_features(view.x[:, j], origins, view.feature_context, view.dt, view.season, h)


# ---------------------------------------------------------------------------------- Ridge


class Ridge(Forecaster):
    name = "ridge"

    @staticmethod
    def _solve(X: np.ndarray, y: np.ndarray, alphas: list[float]) -> dict[str, Any]:
        mu = X.mean(0)
        sd = X.std(0)
        sd[sd == 0] = 1.0
        Z = (X - mu) / sd
        ym = y.mean()
        evals, evecs = np.linalg.eigh(Z.T @ Z)
        zy = evecs.T @ (Z.T @ (y - ym))
        W = np.stack([evecs @ (zy / (evals + a)) for a in alphas], axis=1)  # (p, n_alpha)
        return {"mu": mu, "sd": sd, "ym": ym, "W": W}

    @staticmethod
    def _apply(m: dict[str, Any], X: np.ndarray) -> np.ndarray:
        return ((X - m["mu"]) / m["sd"]) @ m["W"] + m["ym"]  # (n, n_alpha)

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        alphas = list(config["alpha"])
        leads = config["leads"]
        self.models: dict[tuple[int, int], dict[str, Any]] = {}
        o = val.origins
        P = np.empty((len(alphas), o.size, len(leads), train.n_nodes))
        T = np.empty((o.size, len(leads), train.n_nodes))
        self.info["n_train_rows"] = {}
        for j in range(train.n_nodes):
            for li, h in enumerate(leads):
                X, y = _xy(train, j, h)
                if X.shape[0] < 50:
                    raise RuntimeError(f"ridge: only {X.shape[0]} train rows (node {j}, h {h})")
                m = self._solve(X, y, alphas)
                self.models[(j, h)] = m
                self.info["n_train_rows"][h] = int(X.shape[0])
                d = self._apply(m, _xo(val, j, o, h))
                P[:, :, li, j] = (d + val.x[o, j][:, None]).T
                T[:, li, j] = val.y[o + h, j]
        scores = {a: val_mae(P[k], T) for k, a in enumerate(alphas)}
        best = min(scores, key=lambda a: scores[a])
        self.k = alphas.index(best)
        self.chosen = {"alpha": best}
        self.info["val_mae_grid"] = {str(a): s for a, s in scores.items()}
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        out = np.empty((origins.size, len(leads), history.n_nodes))
        for j in range(history.n_nodes):
            for li, h in enumerate(leads):
                d = self._apply(self.models[(j, h)], _xo(history, j, origins, h))[:, self.k]
                out[:, li, j] = history.x[origins, j] + d
        return out


# ------------------------------------------------------------------------------- LightGBM

LGB_BASE = {
    "objective": "l2",
    "learning_rate": 0.05,
    "min_data_in_leaf": 50,
    "feature_fraction": 0.9,
    "bagging_fraction": 1.0,
    "bagging_freq": 0,
    "deterministic": True,
    "force_col_wise": True,
    "verbosity": -1,
}
MAX_TREES = 2000
PATIENCE = 100


def _lgb_fit(X, y, Xv, yv, num_leaves, seed, threads, categorical=None):
    import lightgbm as lgb

    params = {**LGB_BASE, "num_leaves": num_leaves, "seed": seed, "num_threads": threads}
    dtr = lgb.Dataset(X, y, categorical_feature=categorical or "auto", free_raw_data=True)
    dva = lgb.Dataset(Xv, yv, reference=dtr, categorical_feature=categorical or "auto")
    bst = lgb.train(
        params,
        dtr,
        num_boost_round=MAX_TREES,
        valid_sets=[dva],
        callbacks=[lgb.early_stopping(PATIENCE, verbose=False)],
    )
    return bst


def _local_node(view_tr, view_va, j, leads, leaves_grid, seed, outdir):
    """Fit every (lead, num_leaves) for one node; save models; return val predictions."""
    o = view_va.origins
    res = {}
    for h in leads:
        X, y = _xy(view_tr, j, h)
        Xv = _xo(view_va, j, o, h)
        yv = view_va.y[o + h, j] - view_va.x[o, j]
        for nl in leaves_grid:
            bst = _lgb_fit(X, y, Xv, yv, nl, seed, 1)
            path = Path(outdir) / f"n{j}_h{h}_l{nl}.txt"
            bst.save_model(str(path), num_iteration=bst.best_iteration)
            res[(h, nl)] = (
                bst.predict(Xv, num_iteration=bst.best_iteration) + view_va.x[o, j],
                int(bst.best_iteration),
                int(X.shape[0]),
            )
    return j, res


def _local_predict(x_col, view_meta, origins, j, leads, nl, outdir):
    import lightgbm as lgb

    out = np.empty((origins.size, len(leads)))
    for li, h in enumerate(leads):
        bst = lgb.Booster(model_file=str(Path(outdir) / f"n{j}_h{h}_l{nl}.txt"))
        X = lag_features(x_col, origins, *view_meta, h)
        out[:, li] = x_col[origins] + bst.predict(X)
    return j, out


class LightGBMLocal(Forecaster):
    name = "lgbm_local"

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        leads = config["leads"]
        grid = list(config["num_leaves"])
        self._tmp = tempfile.TemporaryDirectory(dir=config.get("tmp_dir"))
        outdir = self._tmp.name
        results = Parallel(n_jobs=config.get("n_jobs", -1))(
            delayed(_local_node)(train, val, j, leads, grid, seed, outdir)
            for j in range(train.n_nodes)
        )
        o = val.origins
        T = np.stack([val.y[o + h] for h in leads], axis=1)
        scores = {}
        iters: dict[int, list[int]] = {nl: [] for nl in grid}
        for nl in grid:
            P = np.empty_like(T)
            for j, res in results:
                for li, h in enumerate(leads):
                    P[:, li, j] = res[(h, nl)][0]
                    iters[nl].append(res[(h, nl)][1])
            scores[nl] = val_mae(P, T)
        best = min(scores, key=lambda k: scores[k])
        self.chosen = {"num_leaves": best}
        self.info["val_mae_grid"] = {str(k): v for k, v in scores.items()}
        self.info["best_iter_median"] = float(np.median(iters[best]))
        self.info["best_iter_max"] = int(np.max(iters[best]))
        self._outdir, self._leads = outdir, leads
        self._n_jobs = config.get("n_jobs", -1)
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        meta = (history.feature_context, history.dt, history.season)
        nl = self.chosen["num_leaves"]
        res = Parallel(n_jobs=self._n_jobs)(
            delayed(_local_predict)(
                history.x[:, j].copy(), meta, origins, j, leads, nl, self._outdir
            )
            for j in range(history.n_nodes)
        )
        out = np.empty((origins.size, len(leads), history.n_nodes))
        for j, arr in res:
            out[:, :, j] = arr
        return out


LEVEL_CODES = {"machine": 0, "domain": 1, "cluster": 2}


class LightGBMGlobal(Forecaster):
    """One model per lead over all nodes; series scaled by their outer-train mean |level|."""

    name = "lgbm_global"

    def _scale(self, train: SeriesView) -> np.ndarray:
        a, b = train.block
        s = np.nanmean(np.abs(train.y[a:b]), axis=0)
        s[~np.isfinite(s) | (s <= 0)] = 1.0
        return s

    def _stack_origins(self, view: SeriesView, origins: np.ndarray, h: int) -> np.ndarray:
        blocks = []
        for j in range(view.n_nodes):
            X = _xo(view, j, origins, h) / self.scale[j]
            lvl = np.full((origins.size, 1), LEVEL_CODES[view.levels[j]], dtype="float64")
            blocks.append(np.concatenate([X, lvl], axis=1))
        return np.concatenate(blocks, axis=0)

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        leads = config["leads"]
        grid = list(config["num_leaves"])
        threads = int(config.get("threads", 8))
        self.scale = self._scale(train)
        o = val.origins
        T = np.stack([val.y[o + h] for h in leads], axis=1)
        preds = {nl: np.empty_like(T) for nl in grid}
        self.models: dict[tuple[int, int], Any] = {}
        iters = {}
        n_rows = {}
        for li, h in enumerate(leads):
            Xs, ys = [], []
            for j in range(train.n_nodes):
                X, y = _xy(train, j, h)
                lvl = np.full((X.shape[0], 1), LEVEL_CODES[train.levels[j]], dtype="float64")
                Xs.append(np.concatenate([X / self.scale[j], lvl], axis=1))
                ys.append(y / self.scale[j])
            X, y = np.concatenate(Xs), np.concatenate(ys)
            n_rows[h] = int(X.shape[0])
            Xv = self._stack_origins(val, o, h)
            yv = np.concatenate(
                [(val.y[o + h, j] - val.x[o, j]) / self.scale[j] for j in range(val.n_nodes)]
            )
            cat = [X.shape[1] - 1]
            for nl in grid:
                bst = _lgb_fit(X, y, Xv, yv, nl, seed, threads, categorical=cat)
                self.models[(h, nl)] = bst
                iters[(h, nl)] = int(bst.best_iteration)
                d = bst.predict(Xv, num_iteration=bst.best_iteration).reshape(val.n_nodes, -1).T
                preds[nl][:, li, :] = val.x[o] + d * self.scale[None, :]
        scores = {nl: val_mae(preds[nl], T) for nl in grid}
        best = min(scores, key=lambda k: scores[k])
        self.chosen = {"num_leaves": best}
        self.info["val_mae_grid"] = {str(k): v for k, v in scores.items()}
        self.info["best_iter"] = {str(h): iters[(h, best)] for h in leads}
        self.info["n_train_rows"] = n_rows
        for key in [k for k in self.models if k[1] != best]:
            del self.models[key]
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        nl = self.chosen["num_leaves"]
        out = np.empty((origins.size, len(leads), history.n_nodes))
        for li, h in enumerate(leads):
            bst = self.models[(h, nl)]
            d = (
                bst.predict(
                    self._stack_origins(history, origins, h), num_iteration=bst.best_iteration
                )
                .reshape(history.n_nodes, -1)
                .T
            )
            out[:, li, :] = history.x[origins] + d * self.scale[None, :]
        return out
