"""Phase 6 B: synthetic smoke and stage plumbing (no data)."""

from __future__ import annotations

from decision_aware.reproduce import stages, synthetic


def test_synthetic_smoke_passes_every_check() -> None:
    res = synthetic.run()
    assert all(res["checks"].values()), res["checks"]
    assert res["cells"] == 4 and res["candidates"] > 0


def test_stage_order_and_partition_parsing() -> None:
    assert stages.STAGES[0] == "data"
    assert stages.STAGES[-1] == ("paper" if stages.PAPER else "eval")
    assert list(stages.stages()) == stages.STAGES
    m = {"data/artifacts/forecasts/dataset=d/metric=cpu/model=ets/variant=default/fold=2/"
         "seed=0/test.parquet": "x", "eval/a.parquet": "y"}  # fmt: skip
    assert stages.partitions(m, "forecasts") == [("d", "cpu", "ets", "default", 2, 0)]
    assert stages.partitions(m, "pcr") == []
