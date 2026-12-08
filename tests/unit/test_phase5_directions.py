"""F7 ≥ 75 % rule (Phase 5, D-043): a zero contrast has no direction."""

from __future__ import annotations

import pandas as pd

from decision_aware.decision.core import PRIMARY, scenarios
from decision_aware.eval.phase5 import directions

SIDS = [s.sid for s in scenarios()]


def frames(sel_vs_c5: dict[str, float]) -> tuple[pd.DataFrame, pd.DataFrame]:
    pc = pd.DataFrame([{"dataset": "d", "metric": "cpu", "scenario": s, "ce_pcr": 1.0,
                        "ce_m_bu": 2.0, "ce_m_td": 0.5, "pcr_vs_m_bu": -1.0, "pcr_vs_m_td": 0.0,
                        "pcr_vs_m_ind": 1.0} for s in SIDS])  # fmt: skip
    rows = []
    for s in SIDS:
        for who, t in (("selector", 1.0 + sel_vs_c5.get(s, 0.0)), ("c1_acc_mint_bu", 2.0),
                       ("c5_no_pcr", 1.0), ("c4_best_static", 0.5)):  # fmt: skip
            rows.append({"set": "primary", "dataset": "d", "metric": "cpu", "lead": 1,
                         "scenario": s, "who": who, "test": t})  # fmt: skip
    return pc, pd.DataFrame(rows)


def test_zero_primary_has_no_direction() -> None:
    _, s = directions(*frames({}))
    s = s.set_index("claim")
    h4 = s.loc["H4 selector vs selector without PCR (c5)"]
    assert h4.direction == "none" and not h4.holds_75 and h4.share_same == 0.0
    td = s.loc["H2 PCR vs M-TD"]
    assert td.direction == "none" and not td.holds_75


def test_nonzero_direction_and_rule() -> None:
    other = [x for x in SIDS if x != PRIMARY]
    # primary better; 8 of the 11 others better, 3 exactly zero → 9/12 = 0.75 holds
    d = {PRIMARY: -0.1, **{x: -0.1 for x in other[:8]}}
    _, s = directions(*frames(d))
    h4 = s.set_index("claim").loc["H4 selector vs selector without PCR (c5)"]
    assert h4.direction == "PCR/selector better" and h4.share_same == 0.75 and h4.holds_75
    s2 = directions(*frames({PRIMARY: -0.1, **{x: -0.1 for x in other[:7]}}))[1]
    assert not s2.set_index("claim").loc["H4 selector vs selector without PCR (c5)"].holds_75
    s = s.set_index("claim")
    assert s.loc["H2 PCR vs M-BU"].direction == "PCR/selector better"
    assert s.loc["H2 PCR vs M-IND"].direction == "worse"
    assert s.loc["H5 selector vs best static (c4)"].holds_75
