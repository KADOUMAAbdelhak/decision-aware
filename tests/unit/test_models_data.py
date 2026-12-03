"""Framework tests that need the processed data (skipped when the data root is unavailable)
or the cached Chronos-Bolt weights."""

from __future__ import annotations

import importlib.util
import json
import os

import numpy as np
import pandas as pd
import pytest

from decision_aware.settings import data_paths


def _has_data() -> bool:
    try:
        return (data_paths().processed / "timetrack" / "splits_phase1.json").exists()
    except Exception:
        return False


needs_data = pytest.mark.skipif(not _has_data(), reason="processed data not available")


@needs_data
@pytest.mark.parametrize("ds", ["timetrack", "alibaba2018"])
def test_persistence_reproduces_phase1_naive_mae(ds: str) -> None:
    """Persistence wrapper on the Phase 1 fold-1 outer-train span reproduces the Phase 1
    characterisation persistence MAE (same span, same pairs) for every node and lead."""
    from decision_aware.models.data import load_fold
    from decision_aware.models.naive import Persistence
    from decision_aware.splits.folds import grid_segments

    proc = data_paths().processed / ds
    old = json.loads((proc / "splits_phase1.json").read_text())
    lo = old["folds"][0]["train"]["start_idx"]
    hi = old["folds"][0]["train"]["end_idx_exclusive"]
    ch = pd.read_parquet(proc / "characterisation.parquet")
    n_checked = 0
    for metric in old["metrics"]:
        fd = load_fold(ds, metric, 1)
        v = fd.full
        m = Persistence()
        for name, h in old["leads_steps"].items():
            for j, node in enumerate(v.nodes):
                y = v.y[lo:hi, j]
                seg = grid_segments(np.isfinite(y), 2)
                t = np.arange(y.size - h)
                ok = (
                    np.isfinite(y[t])
                    & np.isfinite(y[t + h])
                    & (seg[t] == seg[t + h])
                    & (seg[t] >= 0)
                )
                o = t[ok] + lo
                f = m.predict_array(v.select([j]), o, [h])[:, 0, 0]
                mae = float(np.mean(np.abs(v.y[o + h, j] - f)))
                ref = ch[(ch.metric == metric) & (ch.node == node)][f"pers_mae_{name}"].item()
                assert mae == pytest.approx(ref, rel=1e-10, abs=1e-12), (metric, node, name)
                n_checked += 1
    assert n_checked > 0


def _chronos_cached() -> bool:
    if importlib.util.find_spec("chronos") is None or not _has_data():
        return False
    hub = data_paths().artifacts / "hf" / "hub"
    return any(hub.glob("models--amazon--chronos-bolt-small")) or bool(
        os.environ.get("DA_TEST_CHRONOS")
    )


@pytest.mark.skipif(not _chronos_cached(), reason="chronos-bolt-small weights not cached")
def test_chronos_future_invariance() -> None:
    import sys

    from decision_aware.models.foundation import ChronosBolt

    sys.path.insert(0, os.path.dirname(__file__))
    from test_models import LEADS, synth_view

    v = synth_view(T=1500, gap=None)
    m = ChronosBolt().fit(v, v, {"leads": LEADS, "device": "cpu"}, 0)
    o = np.array([900, 1200])
    f0 = m.predict_array(v, o, LEADS)
    for k, oo in enumerate(o):
        vp = v.truncated(v.end)
        vp.x[oo + 1 :] += 1e3
        vp.y[oo + 1 :] += 1e3
        np.testing.assert_allclose(m.predict_array(vp, np.array([oo]), LEADS)[0], f0[k], rtol=1e-5)
