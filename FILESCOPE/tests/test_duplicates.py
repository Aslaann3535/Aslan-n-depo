import os
import threading

from core.duplicate_finder import PARTIAL_BYTES, find_duplicates, hash_file


def _w(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return str(p)


def test_groups_by_content(tmp_path):
    a = _w(tmp_path / "x" / "a.bin", b"same-content" * 100)
    b = _w(tmp_path / "y" / "b.bin", b"same-content" * 100)
    c = _w(tmp_path / "z" / "c.bin", b"same-content" * 100)
    _w(tmp_path / "d.bin", b"other-content" * 92)           # farklı boyut
    _w(tmp_path / "e.bin", b"Same-content" * 100)           # aynı boyut, farklı içerik
    r = find_duplicates(str(tmp_path))
    assert r.completed and len(r.groups) == 1
    g = r.groups[0]
    assert sorted(g.paths) == sorted([a, b, c])
    assert g.size == 1200 and g.wasted == 2400 and r.wasted_total == 2400
    assert len(g.digest) == 64


def test_large_files_differ_after_partial_prefix(tmp_path):
    prefix = b"P" * PARTIAL_BYTES
    _w(tmp_path / "1.bin", prefix + b"A" * 5000)
    _w(tmp_path / "2.bin", prefix + b"B" * 5000)    # ilk 64 KiB aynı, sonu farklı
    _w(tmp_path / "3.bin", prefix + b"A" * 5000)
    r = find_duplicates(str(tmp_path))
    assert len(r.groups) == 1
    assert sorted(os.path.basename(p) for p in r.groups[0].paths) == ["1.bin", "3.bin"]
    assert r.hashed_bytes > 0


def test_min_size_and_empty_files(tmp_path):
    _w(tmp_path / "e1", b"")
    _w(tmp_path / "e2", b"")
    _w(tmp_path / "s1", b"abc")
    _w(tmp_path / "s2", b"abc")
    assert find_duplicates(str(tmp_path)).groups[0].size == 3     # boş dosyalar yok sayıldı
    assert find_duplicates(str(tmp_path), min_size=10).groups == []


def test_hardlinks_are_not_duplicates(tmp_path):
    a = _w(tmp_path / "a", b"q" * 500)
    try:
        os.link(a, str(tmp_path / "hl"))
    except OSError:
        return
    assert find_duplicates(str(tmp_path)).groups == []


def test_no_files_deleted(tmp_path):
    for n in "abc":
        _w(tmp_path / n, b"dup" * 50)
    find_duplicates(str(tmp_path))
    assert sorted(os.listdir(tmp_path)) == ["a", "b", "c"]


def test_cancel(tmp_path):
    for i in range(40):
        _w(tmp_path / f"{i}", b"z" * 2000)
    ev = threading.Event()
    ev.set()
    r = find_duplicates(str(tmp_path), cancel=ev)
    assert r.status == "cancelled" and r.groups == []


def test_cancel_during_hashing(tmp_path):
    for i in range(10):
        _w(tmp_path / f"{i}", b"z" * 2000)
    n = {"c": 0}

    class C:
        def is_set(self):
            n["c"] += 1
            return n["c"] > 15

    r = find_duplicates(str(tmp_path), cancel=C())
    assert r.status == "cancelled"


def test_unreadable_file_skipped(tmp_path, monkeypatch):
    a = _w(tmp_path / "a", b"k" * 300)
    _w(tmp_path / "b", b"k" * 300)
    _w(tmp_path / "c", b"k" * 300)
    import core.duplicate_finder as df
    real = df.hash_file

    def fake(path, cancel=None, limit=None):
        if path == a:
            raise PermissionError("denied")
        return real(path, cancel, limit)

    monkeypatch.setattr(df, "hash_file", fake)
    r = df.find_duplicates(str(tmp_path))
    assert r.error_count == 1 and len(r.groups) == 1 and len(r.groups[0].paths) == 2


def test_hash_file_matches_hashlib(tmp_path):
    import hashlib
    data = os.urandom(3 * 1024 * 1024 + 17)
    p = tmp_path / "r"
    p.write_bytes(data)
    assert hash_file(str(p)) == hashlib.sha256(data).hexdigest()
    assert hash_file(str(p), limit=10) == hashlib.sha256(data[:10]).hexdigest()


def test_progress_stages(tmp_path):
    for n in "ab":
        _w(tmp_path / n, b"v" * (PARTIAL_BYTES + 10))
    stages = set()
    find_duplicates(str(tmp_path), progress=lambda p: stages.add(p.stage))
    assert {"walk"} <= stages
