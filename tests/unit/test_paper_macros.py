"""Formatters and the result-like digit scan of `da paper macros` / `da paper check`."""

from pathlib import Path

from decision_aware.paper import macros as mac


def test_formatters() -> None:
    assert mac.pct(-2.4) == r"$-$2.4\,\%"
    assert mac.rng([-10.0, -2.4]) == r"$-$10.0 to $-$2.4\,\%"
    assert mac.rng([5.7, 13.9]) == r"5.7--13.9\,\%"
    assert mac.integer(6867) == "6{,}867"


def _paper(tmp: Path, body: str) -> Path:
    (tmp / "sections").mkdir()
    (tmp / "main.tex").write_text("\\documentclass{article}\n")
    (tmp / "sections" / "x.tex").write_text(body)
    return tmp


def test_scan_flags_result_digits(tmp_path: Path) -> None:
    p = _paper(tmp_path, "The cost falls by 12.5\\,\\% in 7 of 9 cells.\n")
    hits = mac.scan_sources(p)
    assert hits, "a literal percentage and a k-of-n count must be flagged"


def test_scan_allows_macros_comments_and_refs(tmp_path: Path) -> None:
    body = (
        "Cheaper in \\HThreeHolds of \\HCells cells (\\HThreePct).\n"
        "% a comment with 12.5 % is ignored\n"
        "See Section~\\ref{sec:a} and \\cite{x2019}; tag results-v1.0, prereg v1.3.\n"
    )
    assert mac.scan_sources(_paper(tmp_path, body)) == []
