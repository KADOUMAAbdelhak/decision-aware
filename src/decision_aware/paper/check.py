"""`da paper check`: recompute every number in the claims ledger, every figure sidecar and every
table from the stored evaluation outputs, and fail on any mismatch with the committed files. Also
verify that every input hash recorded in those files matches the archive manifest
(``release/MANIFEST.sha256``).

Comparison rules: numbers are compared exactly as JSON values (floats to 1e-12 relative, which
only absorbs the last-bit noise of a re-run); CLAIMS.md, FIGURES.md, the .tex tables and the
figure PDFs are compared byte for byte (the renders are deterministic)."""

from __future__ import annotations

import hashlib
import json
import math
import tempfile
from pathlib import Path
from typing import Any

from decision_aware.paper import captions, claims, figures, inputs, style, tables

ROOT = style.ROOT
PAPER = ROOT / "docs" / "paper"
MANIFEST = ROOT / "release" / "MANIFEST.sha256"
REL_TOL = 1e-12


def _cmp(a: Any, b: Any, path: str, out: list[str]) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: present in only one of committed / recomputed")
            else:
                _cmp(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b, strict=False)):
            _cmp(x, y, f"{path}[{i}]", out)
    elif isinstance(a, float) or isinstance(b, float):
        if (
            a is None
            or b is None
            or not (
                (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
                or math.isclose(float(a), float(b), rel_tol=REL_TOL, abs_tol=1e-15)
            )
        ):
            out.append(f"{path}: committed {a!r} vs recomputed {b!r}")
    elif a != b:
        out.append(f"{path}: committed {a!r} vs recomputed {b!r}")


def _text(committed: Path, fresh: str, out: list[str]) -> None:
    if not committed.exists():
        out.append(f"{committed.relative_to(ROOT)}: missing")
    elif committed.read_text() != fresh:
        a, b = committed.read_text().splitlines(), fresh.splitlines()
        k = next(
            (i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b))
        )
        out.append(
            f"{committed.relative_to(ROOT)}: differs from a fresh render (first at line {k + 1})"
        )


def check_claims(out: list[str]) -> dict[str, str]:
    md, js = claims.build()
    committed = json.loads((PAPER / "claims_numbers.json").read_text())
    _cmp(committed, json.loads(json.dumps(js, sort_keys=True)), "claims_numbers", out)
    _text(PAPER / "CLAIMS.md", md, out)
    return js["inputs"]


def check_figures(out: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    old = style.OUT
    with tempfile.TemporaryDirectory() as tmp:
        style.OUT = Path(tmp)
        try:
            fresh = figures.render()
            for name, side in fresh.items():
                cpath = old / f"{name}.json"
                if not cpath.exists():
                    out.append(f"figures/{name}.json: missing")
                    continue
                _cmp(json.loads(cpath.read_text()), json.loads(json.dumps(side, sort_keys=True)),
                     f"figures/{name}", out)  # fmt: skip
                pdf = old / f"{name}.pdf"
                if (
                    not pdf.exists()
                    or hashlib.sha256(pdf.read_bytes()).hexdigest() != side["pdf_sha256"]
                ):
                    out.append(f"figures/{name}.pdf: does not match the sidecar / fresh render")
                hashes.update(side["inputs"])
            cap_out = captions.OUT
            captions.OUT = Path(tmp) / "FIGURES.md"
            try:
                captions.write()
                _text(cap_out, captions.OUT.read_text(), out)
            finally:
                captions.OUT = cap_out
        finally:
            style.OUT = old
    return hashes


def check_tables(out: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    committed = json.loads((tables.OUT / "tables.json").read_text())
    for name, (df, tex, h) in tables.build().items():
        _text(tables.OUT / f"{name}.tex", tex, out)
        fresh = {"inputs": h, "values": json.loads(df.to_json(
            orient="records", double_precision=10, default_handler=str))}  # fmt: skip
        _cmp(
            committed.get(name),
            json.loads(json.dumps(fresh, sort_keys=True)),
            f"tables/{name}",
            out,
        )
        hashes.update(h)
    return hashes


def manifest() -> dict[str, str]:
    """``release/MANIFEST.sha256`` → {path: sha256}; lines ``<sha256>  <path>`` (shasum style)."""
    m = {}
    for line in MANIFEST.read_text().splitlines():
        if line and not line.startswith("#"):
            h, p = line.split(maxsplit=1)
            m[p.strip()] = h
    return m


def check_manifest(hashes: dict[str, str], out: list[str]) -> int:
    if not MANIFEST.exists():
        out.append("release/MANIFEST.sha256: missing (run `da release build`)")
        return 0
    m = manifest()
    for name, h in sorted(hashes.items()):
        keys = [k for k in (f"eval/{name}", f"data/artifacts/{name}") if k in m]
        if not keys:
            out.append(f"manifest: input {name} not listed")
        elif not any(m[k] == h for k in keys):
            out.append(f"manifest: input {name} hash differs from the archive manifest")
    return len(hashes)


def run(manifest_check: bool = True) -> tuple[list[str], dict[str, int]]:
    out: list[str] = []
    inputs.reset()
    h = check_claims(out)
    h |= check_figures(out)
    h |= check_tables(out)
    n_in = check_manifest(h, out) if manifest_check else 0
    from decision_aware.paper import macros
    from decision_aware.paper.count import check_closer

    mi = macros.check(out)
    macros.check_assets(out)
    info = {"inputs": len(h), "inputs_in_manifest": n_in, **mi}
    if macros.CLOSER_DIR.exists():  # paper-closer/ (Phase 8): macros, assets, digits, length
        mc = macros.check(out, macros.CLOSER_DIR)
        macros.check_assets(out, macros.CLOSER_DIR)
        info["closer_digit_hits"] = mc["digit_hits"]
        info["closer_unused"] = mc["unused"]
        info.update(check_closer(out, macros.CLOSER_DIR))
    if macros.AINA_DIR.exists():  # paper-aina/ (Phase 9): macros, assets, digits, 12 pages
        from decision_aware.paper.count import check_aina

        ma = macros.check(out, macros.AINA_DIR)
        macros.check_assets(out, macros.AINA_DIR)
        info["aina_digit_hits"] = ma["digit_hits"]
        info["aina_unused"] = ma["unused"]
        info.update(check_aina(out, macros.AINA_DIR))
    return out, info
