"""Hierarchy specification and summing matrix ``S``.

A hierarchy is given by its bottom series and, for every aggregate level (top first), a
mapping ``bottom -> node``. ``S`` has one row per node (top level first, bottoms last) and
one column per bottom series, with ``S[node, b] = 1`` iff ``b`` aggregates into ``node``.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass
class HierarchySpec:
    name: str
    metric: str
    unit: str
    bottoms: list[str]
    # aggregate levels from top to just above bottom: level name -> {bottom: node}
    levels: dict[str, dict[str, str]]
    bottom_level: str = "machine"
    # optional per-bottom weights used to construct bottom series (e.g. cores for CPU)
    weights: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if len(set(self.bottoms)) != len(self.bottoms):
            raise ValueError("duplicate bottom series")
        for lvl, mapping in self.levels.items():
            missing = set(self.bottoms) - set(mapping)
            if missing:
                raise ValueError(f"level {lvl}: bottoms without parent {sorted(missing)}")
        self._check_nesting()

    def _check_nesting(self) -> None:
        """Each lower-level node must have exactly one parent at every higher level."""
        names = list(self.levels)
        for upper, lower in itertools.pairwise(names):
            up, lo = self.levels[upper], self.levels[lower]
            parent: dict[str, str] = {}
            for b in self.bottoms:
                p = parent.setdefault(lo[b], up[b])
                if p != up[b]:
                    raise ValueError(
                        f"{lower} node {lo[b]!r} maps to several {upper} nodes ({p}, {up[b]})"
                    )

    @property
    def level_names(self) -> list[str]:
        return [*self.levels, self.bottom_level]

    def nodes(self) -> list[tuple[str, str]]:
        """(level, node) pairs in S row order."""
        out: list[tuple[str, str]] = []
        for lvl, mapping in self.levels.items():
            seen = list(dict.fromkeys(mapping[b] for b in self.bottoms))
            out.extend((lvl, n) for n in sorted(seen))
        out.extend((self.bottom_level, b) for b in self.bottoms)
        return out

    def summing_matrix(self) -> pd.DataFrame:
        nodes = self.nodes()
        S = np.zeros((len(nodes), len(self.bottoms)), dtype=np.int8)
        col = {b: j for j, b in enumerate(self.bottoms)}
        for i, (lvl, node) in enumerate(nodes):
            if lvl == self.bottom_level:
                S[i, col[node]] = 1
            else:
                for b in self.bottoms:
                    if self.levels[lvl][b] == node:
                        S[i, col[b]] = 1
        index = pd.MultiIndex.from_tuples(nodes, names=["level", "node"])
        return pd.DataFrame(S, index=index, columns=pd.Index(self.bottoms, name="bottom"))

    def counts(self) -> dict[str, int]:
        c: dict[str, int] = {}
        for lvl, _ in self.nodes():
            c[lvl] = c.get(lvl, 0) + 1
        return c

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "metric": self.metric,
            "unit": self.unit,
            "bottom_level": self.bottom_level,
            "bottoms": list(self.bottoms),
            "levels": {k: dict(v) for k, v in self.levels.items()},
            "weights": {k: float(v) for k, v in self.weights.items()},
            "nodes_per_level": self.counts(),
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> HierarchySpec:
        return cls(
            name=d["name"],
            metric=d["metric"],
            unit=d["unit"],
            bottoms=list(d["bottoms"]),
            levels={k: dict(v) for k, v in d["levels"].items()},
            bottom_level=d.get("bottom_level", "machine"),
            weights=dict(d.get("weights", {})),
            notes=list(d.get("notes", [])),
        )


def two_level(
    name: str, metric: str, unit: str, bottoms: list[str], top: str = "cluster"
) -> HierarchySpec:
    return HierarchySpec(name, metric, unit, bottoms, {"cluster": dict.fromkeys(bottoms, top)})


def three_level(
    name: str,
    metric: str,
    unit: str,
    bottom_to_group: dict[str, str],
    group_level: str = "group",
    top: str = "cluster",
) -> HierarchySpec:
    bottoms = sorted(bottom_to_group)
    return HierarchySpec(
        name,
        metric,
        unit,
        bottoms,
        {"cluster": dict.fromkeys(bottoms, top), group_level: dict(bottom_to_group)},
    )
