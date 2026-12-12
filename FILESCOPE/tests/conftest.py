import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_API", "pyside6")

import pytest  # noqa: E402


@pytest.fixture
def tree(tmp_path):
    """Bilinen boyutlarda küçük bir dizin ağacı."""
    tmp_path = tmp_path / "tree"
    (tmp_path / "a" / "deep").mkdir(parents=True)
    (tmp_path / "b").mkdir()
    (tmp_path / "root.txt").write_bytes(b"x" * 100)
    (tmp_path / "a" / "one.bin").write_bytes(b"1" * 1000)
    (tmp_path / "a" / "deep" / "two.mp4").write_bytes(b"2" * 5000)
    (tmp_path / "b" / "three.pdf").write_bytes(b"3" * 300)
    (tmp_path / "b" / "empty.dat").write_bytes(b"")
    return tmp_path
