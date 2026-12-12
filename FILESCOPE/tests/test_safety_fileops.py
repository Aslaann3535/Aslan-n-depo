import os
import sys

import pytest

from core import fileops
from core.formatting import human_size, parse_size
from core.safety import build_exclude_set, is_protected, is_under


def test_protected_paths():
    assert is_protected("/") and is_protected("/usr/bin/ls") and is_protected(os.path.expanduser("~"))
    assert not is_protected("/tmp/some/file.txt")


def test_is_under():
    assert is_under("/a/b/c", "/a/b") and not is_under("/a/bc", "/a/b") and is_under("/a/b", "/a/b")


def test_exclude_set_defaults():
    s = build_exclude_set(["/foo"], True)
    assert os.path.normcase("/foo") in s and (sys.platform.startswith("win") or "/proc" in s)
    assert "/proc" not in build_exclude_set([], False)


def test_delete_disabled_by_default(tmp_path):
    f = tmp_path / "keep.txt"
    f.write_text("x")
    with pytest.raises(fileops.DeletionDisabled):
        fileops.move_to_recycle_bin([str(f)], allow_delete=False)
    assert f.exists()


def test_delete_refuses_protected(tmp_path):
    with pytest.raises(fileops.ProtectedPathError):
        fileops.move_to_recycle_bin(["/usr/bin/ls"], allow_delete=True)


def test_delete_goes_to_trash(tmp_path, monkeypatch):
    f = tmp_path / "x.txt"
    f.write_text("x")
    calls = []
    import send2trash
    monkeypatch.setattr(send2trash, "send2trash", lambda p: calls.append(p))
    assert fileops.move_to_recycle_bin([str(f)], allow_delete=True) == [str(f)]
    assert calls == [str(f)]


def test_properties(tmp_path):
    f = tmp_path / "a.PNG"
    f.write_bytes(b"1234")
    p = fileops.file_properties(str(f))
    assert p.size == 4 and p.category == "Görsel" and p.extension == ".png" and not p.is_dir
    assert fileops.file_properties(str(tmp_path)).is_dir


def test_formatting():
    assert human_size(0) == "0 B" and human_size(1536) == "1.5 KB" and human_size(1 << 30) == "1.0 GB"
    assert parse_size("1.5 GB") == int(1.5 * (1 << 30)) and parse_size("300mb") == 300 << 20
    assert parse_size("2048") == 2048
    with pytest.raises(ValueError):
        parse_size("abc")
