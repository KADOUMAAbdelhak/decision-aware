"""C11: an evaluation cache must never return a result computed from different inputs."""

from __future__ import annotations

import json

import pandas as pd

from decision_aware.eval.cache import cached, write_output


def test_changed_input_is_not_served_from_cache(tmp_path) -> None:
    src = tmp_path / "part.parquet"
    pd.DataFrame({"y": [1.0, 2.0]}).to_parquet(src)
    calls = []

    def compute():
        calls.append(1)
        return {"m": pd.DataFrame({"s": [pd.read_parquet(src).y.sum()]})}

    stem = tmp_path / "cache" / "p"
    a, hit = cached(stem, [src], compute, ["m"])
    assert not hit and a["m"].s.item() == 3.0
    b, hit = cached(stem, [src], compute, ["m"])
    assert hit and len(calls) == 1 and b["m"].s.item() == 3.0
    # same path, same config, new content (a forced re-run): must recompute
    pd.DataFrame({"y": [1.0, 5.0]}).to_parquet(src)
    c, hit = cached(stem, [src], compute, ["m"])
    assert not hit and len(calls) == 2 and c["m"].s.item() == 6.0


def test_output_manifest_records_content_hash(tmp_path) -> None:
    from decision_aware.manifest import sha256_file

    p = tmp_path / "out.parquet"
    man = write_output(pd.DataFrame({"a": [1]}), p, {"in": "abc"})
    stored = json.loads(p.with_suffix(".manifest.json").read_text())
    assert stored["sha256"] == sha256_file(p) == man["sha256"]
    assert stored["inputs_sha256"] == {"in": "abc"}
