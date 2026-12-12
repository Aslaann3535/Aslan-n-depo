"""Güvenlik kuralları: korunan sistem yolları ve tarama hariç tutma listesi.

Tarama yalnızca OKUR. Silme/taşıma gibi değiştirici işlemler `is_protected`
yollarda her zaman reddedilir.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

IS_WINDOWS = sys.platform.startswith("win")


def norm(path: str | os.PathLike) -> str:
    """Karşılaştırma için normalleştirilmiş yol (Windows'ta büyük/küçük harf duyarsız)."""
    return os.path.normcase(os.path.abspath(os.fspath(path)))


def default_excludes() -> list[str]:
    """Taranması anlamsız/tehlikeli sanal ve özel klasörler."""
    if IS_WINDOWS:
        out = []
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            root = f"{letter}:\\"
            out += [root + "$Recycle.Bin", root + "System Volume Information"]
        return out
    return ["/proc", "/sys", "/dev", "/run", "/snap"]


def protected_paths() -> list[str]:
    """Silme/değiştirme işlemlerinin ASLA yapılmayacağı kökler (altları dahil)."""
    if IS_WINDOWS:
        env = os.environ
        cands = [
            env.get("SystemRoot", r"C:\Windows"),
            env.get("ProgramFiles", r"C:\Program Files"),
            env.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            env.get("ProgramData", r"C:\ProgramData"),
            r"C:\Recovery", r"C:\Boot",
        ]
        return [c for c in cands if c]
    return ["/bin", "/boot", "/dev", "/etc", "/lib", "/lib32", "/lib64", "/proc",
            "/run", "/sbin", "/sys", "/usr", "/var", "/opt", "/snap"]


def is_drive_or_fs_root(path: str | os.PathLike) -> bool:
    p = Path(os.path.abspath(os.fspath(path)))
    return p == Path(p.anchor)


def is_under(path: str, parent: str) -> bool:
    p, q = norm(path), norm(parent)
    return p == q or p.startswith(q.rstrip(os.sep) + os.sep)


def is_protected(path: str | os.PathLike) -> bool:
    """Bu yol sistem tarafından korunuyor mu? (silme/değiştirme yasak)"""
    if is_drive_or_fs_root(path):
        return True
    ps = os.fspath(path)
    # kullanıcı klasörünün kendisi (silinmesi felaket) de korunur
    if norm(ps) == norm(Path.home()):
        return True
    return any(is_under(ps, root) for root in protected_paths())


def build_exclude_set(user_excludes: list[str] | tuple[str, ...] = (),
                      skip_system: bool = True) -> frozenset[str]:
    items = list(user_excludes)
    if skip_system:
        items += default_excludes()
    return frozenset(norm(p) for p in items if p)
