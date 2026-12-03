"""Property-based tests: random series with injected gaps never produce leaking folds."""

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from decision_aware.hierarchy.spec import three_level
from decision_aware.hierarchy.verify import coherent_from_bottoms, identity_errors
from decision_aware.splits.folds import (
    attach_origins,
    grid_segments,
    make_folds,
    max_feasible_folds,
)
from decision_aware.splits.leakage import check_all


@st.composite
def gappy(draw: st.DrawFn) -> tuple[np.ndarray, list[int], int]:
    n = draw(st.integers(400, 1500))
    obs = np.ones(n, dtype=bool)
    for _ in range(draw(st.integers(0, 12))):
        start = draw(st.integers(0, n - 1))
        length = draw(st.integers(1, 40))
        obs[start : start + length] = False
    leads = sorted(set(draw(st.lists(st.integers(1, 12), min_size=1, max_size=4))))
    context = draw(st.integers(1, 64))
    return obs, leads, context


@settings(max_examples=150, deadline=None)
@given(gappy(), st.integers(1, 5))
def test_folds_never_leak(data: tuple, k: int) -> None:
    obs, leads, context = data
    seg = grid_segments(obs, 2)
    n = obs.size
    embargo = max(leads) + 3
    kmax = max_feasible_folds(n, 50, 30, embargo, leads, 60)
    if kmax < 1:
        return
    k = min(k, kmax)
    folds = make_folds(n, k, 50, 30, embargo, leads, 60)
    attach_origins(folds, obs, seg, leads, context)
    check_all(folds, obs, seg, leads, context)
    for f in folds:
        for name in ("train", "val", "test"):
            o = f.origins[name]
            # every origin is valid for every lead (common origin set)
            for h in leads:
                assert obs[o + h].all()
            b = getattr(f, name)
            # no window touches a long-gap point; context fits; targets inside the block
            for i in o:
                assert i - context + 1 >= 0
                assert (seg[i - context + 1 : i + max(leads) + 1] >= 0).all()
                assert b.start <= i and i + max(leads) < b.end
        # no train target inside val/test
        tr = f.origins["train"]
        if tr.size:
            assert tr.max() + max(leads) < f.val.start


@settings(max_examples=60, deadline=None)
@given(
    st.lists(st.sampled_from(["g1", "g2", "g3"]), min_size=2, max_size=12),
    st.integers(5, 60),
)
def test_constructed_hierarchy_is_exact(groups: list[str], T: int) -> None:
    mapping = {f"m{i}": g for i, g in enumerate(groups)}
    spec = three_level("h", "m", "u", mapping)
    rng = np.random.default_rng(T)
    import pandas as pd

    bottoms = pd.DataFrame(rng.uniform(0, 1e9, (T, len(mapping))), columns=spec.bottoms)
    full = coherent_from_bottoms(bottoms, spec)
    assert all(r.max_rel < 1e-12 for r in identity_errors(full, spec))
