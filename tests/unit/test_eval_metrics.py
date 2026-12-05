import numpy as np
import pandas as pd

from decision_aware.eval.metrics import coherence, node_metrics, parent_children
from decision_aware.hierarchy.spec import three_level


def _spec():
    return three_level("x", "cpu", "u", {"a": "d1", "b": "d1", "c": "d2"}, group_level="domain")


def test_parent_children_three_level() -> None:
    pc = parent_children(_spec())
    top = next(k for k in pc if k not in ("d1", "d2"))
    assert sorted(pc[top]) == ["d1", "d2"]
    assert sorted(pc["d1"]) == ["a", "b"] and pc["d2"] == ["c"]


def test_coherence_zero_for_coherent_and_exact_otherwise() -> None:
    spec = _spec()
    nodes = spec.nodes()
    b = {"a": 1.0, "b": 2.0, "c": 4.0}
    val = {"d1": 3.0, "d2": 4.0}
    top = next(n for lvl, n in nodes if lvl not in ("domain", "machine"))
    val[top] = 7.5  # incoherent by 0.5
    rows = []
    for lvl, n in nodes:
        yh = b.get(n, val.get(n))
        rows.append(
            {
                "split": "test",
                "origin_idx": 0,
                "lead": 1,
                "node_id": n,
                "level": lvl,
                "y_hat": yh,
                "y_true": 10.0,
            }
        )
    c = coherence(pd.DataFrame(rows), spec).set_index("parent")
    assert c.loc["d1", "coh_abs"] == 0 and c.loc["d2", "coh_abs"] == 0
    assert c.loc[top, "coh_abs"] == 0.5 and c.loc[top, "coh_rel"] == 0.05


def test_node_metrics_mase_and_peaks() -> None:
    df = pd.DataFrame(
        {
            "split": "test",
            "level": "machine",
            "node_id": "a",
            "lead": 1,
            "origin_idx": np.arange(4),
            "y_hat": [1.0, 2.0, 3.0, 10.0],
            "y_true": [1.0, 1.0, 5.0, 9.0],
        }
    )
    sc = pd.DataFrame(
        {
            "node_id": ["a"],
            "lead": [1],
            "scale_mae": [2.0],
            "scale_mse": [4.0],
            "q90": [4.0],
            "q95": [8.0],
        }
    )
    m = node_metrics(df, sc).iloc[0]
    assert m.mae == 1.0 and m.mase == 0.5
    assert m.q90_n_high == 2 and m.q90_precision == 1.0 and m.q90_recall == 0.5
    assert m.q95_bias == 1.0


def test_zero_scale_node_excluded_from_scaled_losses():
    import pandas as pd

    from decision_aware.eval.metrics import per_origin_scaled_loss

    df = pd.DataFrame(
        {
            "split": "test",
            "level": "machine",
            "node_id": ["a", "b"],
            "lead": 1,
            "origin_idx": 0,
            "origin_ts": 0.0,
            "y_hat": [1.0, 4.0001],
            "y_true": [2.0, 4.0],
        }
    )
    sc = pd.DataFrame({"node_id": ["a", "b"], "lead": [1, 1], "scale_mae": [0.5, 0.0]})
    out = per_origin_scaled_loss(df, sc)
    assert np.isfinite(out.loss).all()
    assert out.loss.item() == 2.0
