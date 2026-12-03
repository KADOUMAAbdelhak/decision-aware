"""Model registry and per-family configuration."""

from __future__ import annotations

from typing import Any

import yaml

from decision_aware.models.base import Forecaster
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


def family_config(model: str, dt: float, leads: list[int]) -> dict[str, Any]:
    fam = dict(models_config()["families"][model])
    fam.pop("only", None)
    fam.pop("seeds", None)
    if "input_minutes" in fam:
        fam["input_sizes"] = [round(m * 60.0 / dt) for m in fam.pop("input_minutes")]
    fam["leads"] = list(leads)
    return fam
