"""Automated completeness check of the forecast store (expected vs present)."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import pyarrow.parquet as pq

from decision_aware.data.common import processed_dir
from decision_aware.models.registry import applicable, models_config, seeds_of, variants_of
from decision_aware.models.store import partition_dir
from decision_aware.settings import DOCS_REPORTS

DATASETS = ("timetrack", "alibaba2018")


def expected_partitions(
    models: list[str] | None = None, variants: tuple[str, ...] | None = None
) -> list[dict[str, Any]]:
    """Every expected partition, one row per (dataset, metric, model, variant, fold, seed).
    ``variants`` filters (default: all that exist under the current amendments)."""
    fams = models or list(models_config()["families"])
    rows = []
    for ds in DATASETS:
        sp = json.loads((processed_dir(ds) / "splits.json").read_text())
        n_leads = len(set(sp["leads_steps"].values()))
        for metric in sp["metrics"]:
            spec = json.loads((processed_dir(ds) / f"hierarchy_{metric}.json").read_text())
            from decision_aware.hierarchy.spec import HierarchySpec

            n_nodes = len(HierarchySpec.from_dict(spec).nodes())
            for model in fams:
                if not applicable(model, ds, metric):
                    continue
                for v in variants_of(model, ds, metric):
                    if variants is not None and v not in variants:
                        continue
                    for f in sp["folds"]:
                        n_o = len(f["val"]["origins_idx"]) + len(f["test"]["origins_idx"])
                        for s in seeds_of(model):
                            rows.append(
                                {
                                    "dataset": ds,
                                    "metric": metric,
                                    "model": model,
                                    "variant": v,
                                    "fold": f["k"],
                                    "seed": s,
                                    "expected_rows": n_o * n_leads * n_nodes,
                                }
                            )
    return rows


def check_store(
    write: bool = False,
    models: list[str] | None = None,
    variants: tuple[str, ...] | None = None,
    report: str = "PHASE2_STORE_CHECK.md",
) -> pd.DataFrame:
    rows = []
    for e in expected_partitions(models, variants):
        d = partition_dir(e["dataset"], e["metric"], e["model"], e["fold"], e["seed"], e["variant"])
        p, m = d / "part.parquet", d / "manifest.json"
        present = p.exists() and m.exists()
        n = pq.ParquetFile(p).metadata.num_rows if present else 0
        status = json.loads(m.read_text()).get("status") if present else None
        rows.append(
            {
                **e,
                "present": present,
                "rows": n,
                "status": status,
                "ok": bool(present and n == e["expected_rows"] and status == "ok"),
            }
        )
    df = pd.DataFrame(rows)
    if write:
        summ = (
            df.groupby(["dataset", "metric", "model", "variant"])
            .agg(
                expected=("ok", "size"),
                complete=("ok", "sum"),
                rows=("rows", "sum"),
                expected_rows=("expected_rows", "sum"),
            )
            .reset_index()
        )
        lines = [
            "# Forecast store completeness",
            "",
            f"Partitions expected: {len(df)}; complete: {int(df.ok.sum())}; "
            f"rows present {int(df.rows.sum()):,} / expected "
            f"{int(df.expected_rows.sum()):,}.",
            "",
            summ.to_markdown(index=False),
            "",
        ]
        missing = df[~df.ok]
        if len(missing):
            lines += [
                "## Incomplete partitions",
                "",
                missing.drop(columns=["ok"]).to_markdown(index=False),
                "",
            ]
        (DOCS_REPORTS / report).write_text("\n".join(lines))
        print(f"{int(df.ok.sum())}/{len(df)} partitions complete")
    return df
