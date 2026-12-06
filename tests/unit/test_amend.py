"""Amendment v1.1: store variants, amended family configs, rule logic (D-029, D-030)."""

from __future__ import annotations

import pandas as pd
import pytest

from decision_aware.models import amend, registry, store


def test_partition_dir_has_variant_level_and_rejects_unknown(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(store, "forecasts_root", lambda: tmp_path)  # no data root needed (CI)
    d = store.partition_dir("timetrack", "cpu", "ridge", 1, 0)
    assert d.parts[-3] == "variant=prereg_v1.0"
    assert store.partition_dir("timetrack", "cpu", "ridge", 1, 0, store.V11).parts[-3] == (
        "variant=prereg_v1.1"
    )
    with pytest.raises(ValueError):
        store.partition_dir("timetrack", "cpu", "ridge", 1, 0, "v2")


def test_migrate_to_variants_is_a_rename_and_idempotent(tmp_path) -> None:
    src = tmp_path / "dataset=a" / "metric=m" / "model=x" / "fold=1" / "seed=0"
    src.mkdir(parents=True)
    (src / "part.parquet").write_bytes(b"abc")
    assert store.migrate_to_variants(tmp_path) == 1
    dst = tmp_path / "dataset=a" / "metric=m" / "model=x" / "variant=prereg_v1.0" / "fold=1"
    assert (dst / "seed=0" / "part.parquet").read_bytes() == b"abc"
    assert not (tmp_path / "dataset=a" / "metric=m" / "model=x" / "fold=1").exists()
    assert store.migrate_to_variants(tmp_path) == 0


def test_amended_family_config_only_for_listed_cells() -> None:
    v10 = registry.family_config("ridge", 60.0, [1, 5], "alibaba2018", "cpu")
    v11 = registry.family_config("ridge", 60.0, [1, 5], "alibaba2018", "cpu", store.V11)
    assert max(v10["alpha"]) == 1000.0
    assert v11["alpha"][-3:] == [1e4, 1e5, 1e6] and v11["alpha"][:6] == v10["alpha"]
    assert registry.primary_variant("ridge", "timetrack", "cpu") == store.V10  # not triggered
    assert registry.variants_of("ridge", "timetrack", "mem") == [store.V10, store.V11]
    assert registry.variants_of("itransformer", "timetrack", "mem") == [store.V10]
    with pytest.raises(ValueError):
        registry.family_config("ridge", 42.3, [1], "timetrack", "cpu", store.V11)
    nn = registry.family_config("patchtst", 42.29, [1, 43], "timetrack", "cpu", store.V11)
    assert nn["max_steps"] == 6000 and nn["architecture"]["hidden_size"] == 64


def _runs(rows):
    return pd.DataFrame(rows)


def test_grid_rule_thresholds_and_two_point_exemption() -> None:
    rows = []
    for k, v in enumerate([1000, 1000, 100, 10]):  # 50 % at the upper edge -> triggers
        rows.append(
            dict(model="ridge", dataset="d", metric="m", fold=k, seed=0, param="alpha",
                 value=v, grid_n=6, at_lo=v == 0.01, at_hi=v == 1000)
        )  # fmt: skip
    for k, v in enumerate([1000, 100, 10, 1]):  # 25 % -> no trigger
        rows.append(
            dict(model="ridge", dataset="d", metric="n", fold=k, seed=0, param="alpha",
                 value=v, grid_n=6, at_lo=False, at_hi=v == 1000)
        )  # fmt: skip
    for k in range(3):  # two-point grid, always the upper endpoint -> exempt
        rows.append(
            dict(model="lgbm_local", dataset="d", metric="m", fold=k, seed=0,
                 param="num_leaves", value=31, grid_n=2, at_lo=False, at_hi=True)
        )  # fmt: skip
    g = amend.grid_rule(_runs(rows)).set_index(["model", "metric"])
    assert g.loc[("ridge", "m"), "triggered"] and g.loc[("ridge", "m"), "edge"] == "upper"
    assert not g.loc[("ridge", "n"), "triggered"]
    assert g.loc[("lgbm_local", "m"), "exempt"] and not g.loc[("lgbm_local", "m"), "triggered"]


def test_budget_rule_counts_runs_without_early_stop() -> None:
    rows = [
        dict(model="dlinear", dataset="d", metric="m", steps_run=s, no_early_stop=s >= 2000,
             best_at_cap=False)
        for s in (2000, 2000, 1500, 1200)
    ] + [
        dict(model="dlinear", dataset="d", metric="n", steps_run=s, no_early_stop=s >= 2000,
             best_at_cap=False)
        for s in (2000, 1500, 1200)
    ]  # fmt: skip
    b = amend.budget_rule(_runs(rows)).set_index("metric")
    assert b.loc["m", "triggered"] and not b.loc["n", "triggered"]
