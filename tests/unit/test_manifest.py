import hashlib
from pathlib import Path

from decision_aware.manifest import (
    combined_hash,
    file_entries,
    is_cached,
    list_files,
    sha256_file,
    write_stamp,
)


def test_sha256_matches_hashlib(tmp_path: Path) -> None:
    p = tmp_path / "a.bin"
    data = b"x" * (3 << 20) + b"tail"
    p.write_bytes(data)
    assert sha256_file(p) == hashlib.sha256(data).hexdigest()


def test_list_files_ignores_appledouble(tmp_path: Path) -> None:
    (tmp_path / "a.csv").write_text("1")
    (tmp_path / "._a.csv").write_text("junk")
    (tmp_path / ".DS_Store").write_text("junk")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.csv").write_text("2")
    names = [p.name for p in list_files(tmp_path)]
    assert names == ["a.csv", "b.csv"]


def test_combined_hash_order_independent(tmp_path: Path) -> None:
    for n in "abc":
        (tmp_path / n).write_text(n)
    e = file_entries(list_files(tmp_path), tmp_path)
    assert combined_hash(e) == combined_hash(list(reversed(e)))
    (tmp_path / "a").write_text("changed")
    assert combined_hash(file_entries(list_files(tmp_path), tmp_path)) != combined_hash(e)


def test_cache_stamp(tmp_path: Path) -> None:
    out = tmp_path / "o.parquet"
    assert not is_cached(out, "h1")
    out.write_text("x")
    write_stamp(out, "h1")
    assert is_cached(out, "h1")
    assert not is_cached(out, "h2")
