"""`da paper count`: characters excluding white space in a manuscript PDF (Phase 8).

CLOSER limits regular papers to 10,000-50,000 characters excluding white space, counted over the
whole PDF including references, tables, graphs and appendices. The count uses the text layer that
pypdf extracts from every page; figure text is included where the figure PDF carries text (the
matplotlib figures embed TrueType text, so their labels count)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# limits enforced by `da paper check` for paper-closer/ (venue limit 50,000; margin kept)
CLOSER_MIN, CLOSER_MAX = 10_000, 49_000


def count_text(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def count_pdf(pdf: Path) -> dict[str, Any]:
    from pypdf import PdfReader

    r = PdfReader(str(pdf))
    per_page = [count_text(p.extract_text() or "") for p in r.pages]
    return {"pdf": pdf.name, "pages": len(per_page), "chars_no_ws": sum(per_page),
            "per_page": per_page}  # fmt: skip


def check_closer(out: list[str], closer_dir: Path) -> dict[str, int]:
    """Count both committed CLOSER PDFs; fail outside [CLOSER_MIN, CLOSER_MAX] or above 12 pages."""
    info = {}
    for name in ("main-anon.pdf", "main.pdf"):
        f = closer_dir / name
        if not f.exists():
            out.append(f"{closer_dir.name}/{name}: missing (run make closer-pdf / closer-pdf-anon)")
            continue
        res = count_pdf(f)
        n = res["chars_no_ws"]
        info[f"count:{closer_dir.name}/{name}"] = n
        if not CLOSER_MIN <= n <= CLOSER_MAX:
            out.append(f"{closer_dir.name}/{name}: {n} characters excluding white space, "
                       f"outside [{CLOSER_MIN}, {CLOSER_MAX}]")  # fmt: skip
        if res["pages"] > 12:
            out.append(f"{closer_dir.name}/{name}: {res['pages']} pages (limit 12)")
    return info


AINA_MAX_PAGES = 12  # AINA 2027: 12 pages including figures, tables and references; no extra pages


def check_aina(out: list[str], aina_dir: Path) -> dict[str, int]:
    """Both committed AINA PDFs must exist and have at most AINA_MAX_PAGES pages (hard limit)."""
    from pypdf import PdfReader

    info = {}
    for name in ("main-anon.pdf", "main.pdf"):
        f = aina_dir / name
        if not f.exists():
            out.append(f"{aina_dir.name}/{name}: missing (run make aina-pdf / aina-pdf-anon)")
            continue
        n = len(PdfReader(str(f)).pages)
        info[f"pages:{aina_dir.name}/{name}"] = n
        if n > AINA_MAX_PAGES:
            out.append(f"{aina_dir.name}/{name}: {n} pages (hard limit {AINA_MAX_PAGES})")
    return info
