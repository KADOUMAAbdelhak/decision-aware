from decision_aware.config import load_dataset_config, load_leads, load_splits


def test_committed_configs_validate() -> None:
    assert load_leads().targets_seconds[0] == "native"
    s = load_splits()
    assert s.min_outer_folds >= 4 and s.gap_factor == 3.0
    for name in ("timetrack", "alibaba2018"):
        cfg = load_dataset_config(name)
        assert cfg.gap_policy.ffill_max_steps_inputs == 2
        assert cfg.gap_policy.ffill_targets is False
