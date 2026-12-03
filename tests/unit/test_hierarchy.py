import numpy as np
import pandas as pd
import pytest

from decision_aware.hierarchy.spec import HierarchySpec, three_level, two_level
from decision_aware.hierarchy.verify import (
    best_core_assignment,
    coherent_from_bottoms,
    count_core_columns,
    identity_errors,
    mean_core_vs_machine,
    weighted_cluster_error,
)


def test_two_level_summing_matrix() -> None:
    spec = two_level("h", "mem", "B", ["a", "b", "c"])
    S = spec.summing_matrix()
    assert S.shape == (4, 3)
    assert S.loc[("cluster", "cluster")].tolist() == [1, 1, 1]
    assert (S.xs("machine").to_numpy() == np.eye(3)).all()


def test_three_level_summing_matrix_and_counts() -> None:
    spec = three_level("h", "cpu", "cores", {"a": "g1", "b": "g1", "c": "g2"}, "domain")
    S = spec.summing_matrix()
    assert spec.counts() == {"cluster": 1, "domain": 2, "machine": 3}
    assert S.loc[("domain", "g1")].tolist() == [1, 1, 0]
    assert S.loc[("domain", "g2")].tolist() == [0, 0, 1]
    assert (S.sum(axis=0) == 3).all()  # each bottom appears once per level


def test_non_nested_rejected() -> None:
    with pytest.raises(ValueError):
        HierarchySpec(
            "h",
            "m",
            "u",
            ["a", "b"],
            {"top": {"a": "T1", "b": "T2"}, "mid": {"a": "G", "b": "G"}},
        )


def _fixture(perturb: float = 0.0) -> tuple[pd.DataFrame, HierarchySpec]:
    rng = np.random.default_rng(0)
    spec = three_level("h", "m", "u", {"a": "g1", "b": "g1", "c": "g2"})
    bottoms = pd.DataFrame(rng.uniform(0, 100, (50, 3)), columns=["a", "b", "c"])
    full = coherent_from_bottoms(bottoms, spec)
    full.loc[10, "cluster"] += perturb
    return full, spec


def test_identity_passes_on_exact_sums() -> None:
    full, spec = _fixture()
    res = identity_errors(full, spec, tolerance_abs=1e-9)
    assert all(r.passes for r in res)
    assert max(r.max_abs for r in res) < 1e-9


def test_identity_fails_on_perturbed_fixture() -> None:
    full, spec = _fixture(perturb=0.5)
    res = {r.node: r for r in identity_errors(full, spec, tolerance_abs=1e-6)}
    assert not res["cluster"].passes
    assert res["cluster"].max_abs == pytest.approx(0.5)
    assert res["g1"].passes and res["g2"].passes


def test_identity_drops_nan_rows_without_imputation() -> None:
    full, spec = _fixture()
    full.loc[3, "a"] = np.nan
    res = identity_errors(full, spec)
    assert all(r.n_timestamps == 49 for r in res)


def test_core_count_derivation_synthetic() -> None:
    rng = np.random.default_rng(1)
    true = {"m1": 4, "m2": 2, "m3": 6}
    T = 200
    per_core = {}
    host_of = {}
    machine = {}
    for h, c in true.items():
        cols = [f"{h}_cpu{j}" for j in range(c)]
        u = rng.uniform(0, 100, (T, c))
        per_core[h] = pd.DataFrame(u, columns=cols)
        host_of.update(dict.fromkeys(cols, h))
        machine[h] = per_core[h].mean(axis=1)
    all_cols = [c for df in per_core.values() for c in df.columns]
    counts = count_core_columns(all_cols, host_of)
    assert counts == true
    for h in true:
        assert mean_core_vs_machine(per_core[h], machine[h])["max_abs"] < 1e-9
    mu = pd.DataFrame(machine)
    cluster = (mu * pd.Series(true)).sum(axis=1) / sum(true.values())
    assert weighted_cluster_error(mu, counts, cluster)["max_abs"] < 1e-9
    wrong = {"m1": 6, "m2": 2, "m3": 4}
    ranked = best_core_assignment(mu, cluster, [wrong, counts])
    assert ranked[0][0] == true
    assert ranked[1][1]["mean_abs"] > 1e-3


def test_aggregate_nan_safe_keeps_other_bottoms():
    import numpy as np

    from decision_aware.hierarchy.spec import three_level
    from decision_aware.hierarchy.verify import aggregate_nan_safe

    spec = three_level("x", "cpu", "u", {"a": "d1", "b": "d1", "c": "d2"}, group_level="domain")
    S = spec.summing_matrix()
    names = [n for _, n in S.index]
    b = np.array([[1.0, np.nan, 3.0], [1.0, 2.0, 3.0]])
    out = aggregate_nan_safe(b, S.to_numpy(dtype="float64"))
    row0 = dict(zip(names, out[0], strict=True))
    assert row0["a"] == 1.0 and row0["c"] == 3.0 and np.isnan(row0["b"])
    assert np.isnan(row0["d1"]) and row0["d2"] == 3.0
    assert np.isnan(next(v for k, v in row0.items() if k not in ("a", "b", "c", "d1", "d2")))
    np.testing.assert_allclose(out[1], b[1] @ S.to_numpy(dtype="float64").T)
