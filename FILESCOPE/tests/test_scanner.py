import os
import threading

import pytest

from core.disk_analyzer import DirTree, filter_files, sort_files
from core.file_scanner import ScanOptions, categorize, scan, walk_files


def test_totals_and_dirs(tree):
    r = scan(str(tree), ScanOptions(skip_system=False))
    assert r.completed
    assert r.total_size == 100 + 1000 + 5000 + 300
    assert r.file_count == 5          # boş dosya da sayılır
    assert r.dir_count == 4           # kök + a + deep + b
    assert r.dir_sizes[str(tree / "a")] == (6000, 2)
    assert r.dir_sizes[str(tree)][0] == r.total_size
    assert [os.path.basename(f.path) for f in r.top_files] == ["two.mp4", "one.bin", "three.pdf", "root.txt"]


def test_ext_and_category(tree):
    r = scan(str(tree))
    assert r.ext_stats[".mp4"] == [1, 5000]
    cats = r.category_stats()
    assert cats["Video"][1] == 5000 and cats["Belge"][1] == 400
    assert categorize("x.PNG") == "Görsel" and categorize("noext") == "Diğer"


def test_top_files_limit_bounds_memory(tmp_path):
    for i in range(50):
        (tmp_path / f"f{i}.bin").write_bytes(b"z" * (i + 1))
    r = scan(str(tmp_path), ScanOptions(top_files_limit=10))
    assert len(r.top_files) == 10
    assert [f.size for f in r.top_files] == list(range(50, 40, -1))
    assert r.file_count == 50 and r.total_size == sum(range(1, 51))


def test_cancel_is_safe_and_partial(tmp_path):
    for i in range(30):
        d = tmp_path / f"d{i}"
        d.mkdir()
        for j in range(30):
            (d / f"{j}.txt").write_text("hello")
    ev = threading.Event()
    seen = {"n": 0}

    class C:
        def is_set(self):
            seen["n"] += 1
            return seen["n"] > 200

    r = scan(str(tmp_path), cancel=C())
    assert r.status == "cancelled"
    assert 0 < r.file_count < 900
    assert r.total_size == r.file_count * 5
    ev.set()
    r2 = scan(str(tmp_path), cancel=ev)
    assert r2.status == "cancelled" and r2.file_count == 0


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlink yok")
def test_symlink_loop_not_followed(tree):
    try:
        os.symlink(str(tree), str(tree / "a" / "loop"), target_is_directory=True)
        os.symlink(str(tree / "root.txt"), str(tree / "link.txt"))
    except OSError:
        pytest.skip("symlink oluşturulamadı")
    r = scan(str(tree))
    assert r.completed
    assert r.total_size == 6400          # bağlantılar sayılmadı, sonsuz döngü yok
    assert r.skipped_count == 2


def test_excludes_and_hidden(tree):
    (tree / ".hidden").mkdir()
    (tree / ".hidden" / "h.bin").write_bytes(b"h" * 77)
    r = scan(str(tree), ScanOptions(excludes=(str(tree / "a"),), skip_hidden=True))
    assert r.total_size == 100 + 300
    r2 = scan(str(tree), ScanOptions(skip_hidden=False))
    assert r2.total_size == 6400 + 77


def test_permission_error_counted(tree, monkeypatch):
    real = os.scandir
    bad = str(tree / "b")

    def fake(path):
        if path == bad:
            raise PermissionError(13, "denied", path)
        return real(path)

    monkeypatch.setattr(os, "scandir", fake)
    r = scan(str(tree))
    assert r.completed and r.error_count == 1
    assert r.total_size == 100 + 1000 + 5000
    assert "denied" in r.error_samples[0]


def test_hardlink_counted_once(tree):
    try:
        os.link(str(tree / "a" / "one.bin"), str(tree / "b" / "hl.bin"))
    except OSError:
        pytest.skip("hard link yok")
    assert scan(str(tree)).total_size == 6400


def test_progress_callback(tree):
    calls = []
    scan(str(tree), progress=lambda p: calls.append((p.files, p.bytes)))
    assert calls and calls[-1] == (5, 6400)


def test_missing_root(tmp_path):
    with pytest.raises(NotADirectoryError):
        scan(str(tmp_path / "yok"))


def test_dirtree_and_sunburst(tree):
    r = scan(str(tree), ScanOptions(skip_system=False))
    t = DirTree.from_result(r)
    kids = t.children(str(tree))
    assert [os.path.basename(k.path) for k in kids] == ["a", "b"]
    sb = t.sunburst(max_depth=2, min_fraction=0)
    assert any(s["depth"] == 2 and s["name"] == "deep" for s in sb)
    assert abs(sum(s["span"] for s in sb if s["depth"] == 1) - (6000 + 300) / 6400) < 1e-9


def test_filter_and_sort(tree):
    r = scan(str(tree))
    big = filter_files(r.top_files, min_size=1000)
    assert {os.path.basename(f.path) for f in big} == {"two.mp4", "one.bin"}
    assert [os.path.basename(f.path) for f in sort_files(r.top_files, "name", False)][0] == "one.bin"
    assert len(filter_files(r.top_files, category="Video")) == 1


def test_walk_files_yields_files(tree):
    names = sorted(os.path.basename(p) for p, _ in walk_files(str(tree)))
    assert names == ["empty.dat", "one.bin", "root.txt", "three.pdf", "two.mp4"]
