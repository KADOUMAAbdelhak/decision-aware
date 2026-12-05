"""Model registry and per-family configuration."""

from __future__ import annotations

from typing import Any

import yaml

from decision_aware.models.base import Forecaster
from decision_aware.models.store import V10, V11
from decision_aware.settings import CONFIG_DIR


def model_classes() -> dict[str, type[Forecaster]]:
    from decision_aware.models.foundation import ChronosBolt
    from decision_aware.models.naive import Persistence, SeasonalNaive
    from decision_aware.models.neural import DLinear, ITransformer, PatchTST
    from decision_aware.models.statespace import ARIMA, ETS
    from decision_aware.models.tabular import LightGBMGlobal, LightGBMLocal, Ridge

    return {
        c.name: c
        for c in (
            Persistence,
            SeasonalNaive,
            ETS,
            ARIMA,
            Ridge,
            LightGBMLocal,
            LightGBMGlobal,
            DLinear,
            PatchTST,
            ITransformer,
            ChronosBolt,
        )
    }


def models_config() -> dict[str, Any]:
    return yaml.safe_load((CONFIG_DIR / "models.yaml").read_text())


def applicable(model: str, dataset: str, metric: str) -> bool:
    fam = models_config()["families"][model]
    only = fam.get("only")
    return only is None or [dataset, metric] in [list(x) for x in only]


def seeds_of(model: str) -> list[int]:
    return list(models_config()["families"][model].get("seeds", [0]))


def amendment(model: str, dataset: str, metric: str, variant: str) -> dict[str, Any] | None:
    """The v1.1 amendment entry that applies to this cell, or None (amendment v1.1, A2)."""
    if variant == V10:
        return None
    a = models_config().get("amendments", {}).get(variant, {}).get(model)
    if a is None or [dataset, metric] not in [list(x) for x in a["cells"]]:
        return None
    return a


def variants_of(model: str, dataset: str, metric: str) -> list[str]:
    """Store variants that exist for a cell: v1.0 always, v1.1 where an A2 rule triggered."""
    return [V10] + ([V11] if amendment(model, dataset, metric, V11) else [])


def primary_variant(model: str, dataset: str, metric: str) -> str:
    return variants_of(model, dataset, metric)[-1]


def family_config(
    model: str,
    dt: float,
    leads: list[int],
    dataset: str | None = None,
    metric: str | None = None,
    variant: str = V10,
) -> dict[str, Any]:
    fam = dict(models_config()["families"][model])
    fam.pop("only", None)
    fam.pop("seeds", None)
    if variant != V10:
        if dataset is None or metric is None:
            raise ValueError("an amended variant needs dataset and metric")
        a = amendment(model, dataset, metric, variant)
        if a is None:
            raise ValueError(f"{variant} does not amend {model} on {dataset}/{metric}")
        fam.update(a["set"])
    if "input_minutes" in fam:
        fam["input_sizes"] = [round(m * 60.0 / dt) for m in fam.pop("input_minutes")]
    fam["leads"] = list(leads)
    return fam
