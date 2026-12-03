import numpy as np

from decision_aware.data.timetrack_pipeline import grid_index, host_columns


def test_grid_index_absorbs_jitter_and_marks_gaps() -> None:
    dt = 42.29
    t = np.cumsum([0, 42.21, 42.39, 42.30, 42.25 * 5, 42.33])
    k = grid_index(t, dt)
    assert k.tolist() == [0, 1, 2, 3, 8, 9]


def test_grid_index_no_drift_over_many_steps() -> None:
    rng = np.random.default_rng(0)
    d = 42.29 + rng.uniform(-0.08, 0.08, 30000)
    t = np.concatenate([[0], np.cumsum(d)])
    k = grid_index(t, 42.29)
    assert (np.diff(k) == 1).all()


def test_host_columns_parses_per_core_names() -> None:
    cols = [
        "timestamp",
        "used_cpu_a:cpu-0",
        "used_cpu_a:cpu-1",
        "free_cpu_a:cpu-0",
        "used_cpu_bb:cpu-10",
    ]
    out = host_columns(cols, "used")
    assert {h: len(c) for h, c in out.items()} == {"a": 2, "bb": 1}
