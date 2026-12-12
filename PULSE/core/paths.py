"""Dosya yolları. Hem normal Python hem PyInstaller EXE altında çalışır."""
from __future__ import annotations

import os
import sys
import tempfile


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_dir() -> str:
    """Uygulamanın (veya EXE'nin) bulunduğu klasör."""
    if is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_path(rel: str) -> str:
    """Pakete gömülü kaynaklar (assets/...)."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def _writable_dir(name: str) -> str:
    primary = os.path.join(app_dir(), name)
    try:
        os.makedirs(primary, exist_ok=True)
        probe = os.path.join(primary, ".write_test")
        with open(probe, "w") as f:
            f.write("x")
        os.remove(probe)
        return primary
    except OSError:
        root = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), ".local", "share")
        fallback = os.path.join(root, "PULSE", name)
        try:
            os.makedirs(fallback, exist_ok=True)
            return fallback
        except OSError:
            return tempfile.mkdtemp(prefix=f"pulse_{name}_")


def data_dir() -> str:
    return _writable_dir("data")


def logs_dir() -> str:
    return _writable_dir("logs")
