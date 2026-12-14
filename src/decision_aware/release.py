"""`da release build`: stage the results archive in ``release/`` (nothing is uploaded).

Included (copied into ``release/``): evaluation outputs (``artifacts/eval``), post-hoc analyses
(``artifacts/revision``, D-058), reports and their figures, run manifests and the
pre-registration (v0.9 exported from commit ed703f9 per D-046; v1.0–v1.3 from their tags).
Locally kept material can be added through an optional, git-ignored ``release.local.json``
in the repository root::

    {"trees": [["docs/<dir>", "<dir>"]], "files": [["<path>", "<target>"]],
     "excluded": ["artifacts/<store>"]}

(trees and files: source relative to the repository root, target relative to ``release/``;
excluded: data-root directories hashed but not copied).

Excluded, recorded by SHA-256 only: raw data (no redistribution, see DATA.md), interim / processed
data derived from it, and the large artifact stores (forecasts, reconcile, decision, PCR, bench,
model cache). ``release/MANIFEST.sha256`` lists every included file (path relative to
``release/``) and every excluded file (path relative to the data root, prefixed ``data/``).
Hashes are cached by (path, size, mtime) so a rebuild only re-reads changed files."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from decision_aware.settings import data_paths, is_appledouble

ROOT = Path(__file__).resolve().parents[2]
REL = ROOT / "release"
LOCAL = ROOT / "release.local.json"
PREREG = "docs/design/PREREGISTRATION.md"
PREREG_VERSIONS = {"v0.9": "ed703f9", "v1.0": "prereg-v1.0", "v1.1": "prereg-v1.1",
                   "v1.2": "prereg-v1.2", "v1.3": "prereg-v1.3"}  # fmt: skip
EXCLUDED = ["raw", "interim", "processed", "artifacts/forecasts", "artifacts/reconcile",
            "artifacts/decision", "artifacts/decision_td_registered", "artifacts/decision_d040",
            "artifacts/pcr", "artifacts/bench", "artifacts/hf"]  # fmt: skip


def _local() -> dict[str, list]:
    """Optional local additions (``release.local.json``); empty when the file is absent."""
    return json.loads(LOCAL.read_text()) if LOCAL.exists() else {}


def excluded() -> list[str]:
    return EXCLUDED + list(_local().get("excluded", []))


def _files(d: Path) -> list[Path]:
    return sorted(p for p in d.rglob("*") if p.is_file() and not is_appledouble(p)
                  and p.name != ".DS_Store")  # fmt: skip


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


class HashCache:
    def __init__(self, path: Path):
        self.path = path
        self.d: dict[str, list] = json.loads(path.read_text()) if path.exists() else {}

    def get(self, key: str, p: Path) -> str:
        st = p.stat()
        c = self.d.get(key)
        if c and c[0] == st.st_size and c[1] == st.st_mtime_ns:
            return c[2]
        h = _sha(p)
        self.d[key] = [st.st_size, st.st_mtime_ns, h]
        return h

    def save(self) -> None:
        self.path.write_text(json.dumps(self.d))


def _copy_tree(src: Path, dst: Path) -> None:
    for p in _files(src):
        t = dst / p.relative_to(src)
        t.parent.mkdir(parents=True, exist_ok=True)
        if not t.exists() or t.stat().st_size != p.stat().st_size or _sha(t) != _sha(p):
            shutil.copy2(p, t)


def stage() -> None:
    dp = data_paths()
    local = _local()
    for sub in ("eval", "reports", "manifests", "preregistration"):
        (REL / sub).mkdir(parents=True, exist_ok=True)
    _copy_tree(dp.artifacts / "eval", REL / "eval")
    for src, dst in local.get("trees", []):
        _copy_tree(ROOT / src, REL / dst)
    _copy_tree(ROOT / "docs" / "reports", REL / "reports")
    if (dp.artifacts / "revision").exists():  # post-hoc analyses (D-058)
        _copy_tree(dp.artifacts / "revision", REL / "revision")
    _copy_tree(dp.artifacts / "manifests", REL / "manifests" / "runs")
    for src, dst in local.get("files", []):
        (REL / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / src, REL / dst)
    for f in ("CITATION.cff", "DATA_LICENSES.md", "LICENSE", "DATA.md", "REPRODUCING.md"):
        if (ROOT / f).exists():
            shutil.copy2(ROOT / f, REL / f)
    for v, ref in PREREG_VERSIONS.items():
        txt = subprocess.run(["git", "show", f"{ref}:{PREREG}"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout  # fmt: skip
        commit = subprocess.run(["git", "rev-list", "-n1", ref], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.strip()  # fmt: skip
        src = f"tag {ref}" if ref.startswith("prereg") else "commit"
        note = " (no tag; D-046)" if v == "v0.9" else ""
        hdr = f"<!-- Pre-registration {v}, exported from {src} {commit} by da release{note} -->\n"
        (REL / "preregistration" / f"PREREGISTRATION_{v}.md").write_text(hdr + txt)


def _human(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.1f} {u}" if u != "B" else f"{int(n)} B"
        n /= 1024
    return str(n)


def _ckey(k: str) -> str:
    return k if k.startswith("data/") else "release/" + k


def build(workers: int = 6) -> dict[str, object]:
    stage()
    dp = data_paths()
    cache = HashCache(dp.artifacts / "release_hash_cache.json")
    inc = [p for p in _files(REL) if p.name not in {"MANIFEST.sha256", "SIZES.md", "README.md"}]
    exc = [p for d in excluded() if (dp.root / d).exists() for p in _files(dp.root / d)]
    jobs = [(str(p.relative_to(REL)), p) for p in inc] + \
           [("data/" + str(p.relative_to(dp.root)), p) for p in exc]  # fmt: skip
    with ThreadPoolExecutor(workers) as ex:
        hashes = list(ex.map(lambda kp: cache.get(_ckey(kp[0]), kp[1]), jobs))
    cache.save()
    size: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for (k, p), _ in zip(jobs, hashes, strict=True):
        if k.startswith("data/artifacts"):
            grp = "/".join(k.split("/")[:3])
        elif k.startswith("data/"):
            grp = "/".join(k.split("/")[:2])
        else:
            grp = "release/" + k.split("/")[0] if "/" in k else "release (top level)"
        size[grp][0] += 1
        size[grp][1] += p.stat().st_size
    inc_b = sum(v[1] for k, v in size.items() if k.startswith("release"))
    exc_b = sum(v[1] for k, v in size.items() if k.startswith("data/"))
    lines = ["# decision-aware results archive — SHA-256 of every file (shasum -a 256 format)",
             "# paths without a prefix are relative to release/ (included in the archive);",
             "# paths prefixed data/ are relative to DA_DATA_ROOT, NOT included (hash only).",
             f"# included: {len(inc)} files, {_human(inc_b)}; excluded (hash only): {len(exc)} "
             f"files, {_human(exc_b)}"]  # fmt: skip
    pairs = sorted(zip(jobs, hashes, strict=True), key=lambda x: x[0][0])
    lines += [f"{h}  {k}" for (k, _), h in pairs]
    (REL / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    rows = sorted(size.items(), key=lambda kv: (not kv[0].startswith("release"), kv[0]))
    md = ["# Archive size summary", "",
          "Generated by `da release build`. *Included* files are in `release/`. *Excluded* files "
          "are not redistributed and are listed in `MANIFEST.sha256` by hash only.", "",
          "| group | status | files | size |", "|---|---|---:|---:|"]  # fmt: skip
    md += [f"| `{k}` | {'included' if k.startswith('release') else 'excluded (hash only)'} | "
           f"{v[0]:,} | {_human(v[1])} |" for k, v in rows]  # fmt: skip
    md += [f"| **total included** | | {len(inc):,} | {_human(inc_b)} |",
           f"| **total excluded** | | {len(exc):,} | {_human(exc_b)} |"]  # fmt: skip
    (REL / "SIZES.md").write_text("\n".join(md) + "\n")
    return {"included": len(inc), "included_bytes": inc_b, "excluded": len(exc),
            "excluded_bytes": exc_b}  # fmt: skip
