"""Dosya işlemleri: Gezgin'de gösterme, açma, özellikler ve (varsayılan KAPALI) güvenli silme."""
from __future__ import annotations

import logging
import os
import stat as stat_mod
import subprocess
import sys
import time
from dataclasses import dataclass

from .file_scanner import categorize
from .safety import is_protected

log = logging.getLogger(__name__)


class DeletionDisabled(PermissionError):
    """Ayarlarda silme kapalıyken silme istendi."""


class ProtectedPathError(PermissionError):
    """Korunan sistem yolu."""


def reveal_in_explorer(path: str) -> None:
    """Dosyayı Windows Gezgini'nde seçili olarak açar (diğer sistemlerde klasörünü açar)."""
    path = os.path.abspath(path)
    if sys.platform.startswith("win"):
        # explorer.exe başarılı olsa da çıkış kodu 1 döndürebilir; sonuç denetlenmez.
        subprocess.Popen(f'explorer /select,"{path}"')  # noqa: S603
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])  # noqa: S603,S607
    else:
        target = path if os.path.isdir(path) else os.path.dirname(path)
        subprocess.Popen(["xdg-open", target])  # noqa: S603,S607


def open_path(path: str) -> None:
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])  # noqa: S603,S607
    else:
        subprocess.Popen(["xdg-open", path])  # noqa: S603,S607


@dataclass
class FileProperties:
    path: str
    name: str
    is_dir: bool
    size: int
    created: float
    modified: float
    accessed: float
    category: str
    extension: str
    hidden: bool
    readonly: bool
    protected: bool


def file_properties(path: str) -> FileProperties:
    st = os.stat(path, follow_symlinks=False)
    name = os.path.basename(path.rstrip("\\/")) or path
    attrs = getattr(st, "st_file_attributes", 0)
    is_dir = stat_mod.S_ISDIR(st.st_mode)
    created = getattr(st, "st_birthtime", None) or (st.st_ctime if sys.platform.startswith("win") else st.st_mtime)
    return FileProperties(
        path=path, name=name, is_dir=is_dir, size=0 if is_dir else st.st_size,
        created=created, modified=st.st_mtime, accessed=st.st_atime,
        category="Klasör" if is_dir else categorize(name),
        extension="" if is_dir else os.path.splitext(name)[1].lower(),
        hidden=name.startswith(".") or bool(attrs & 0x2),
        readonly=bool(attrs & 0x1) or not os.access(path, os.W_OK),
        protected=is_protected(path),
    )


def move_to_recycle_bin(paths: list[str], allow_delete: bool) -> list[str]:
    """Dosyaları GERİ DÖNÜŞÜM KUTUSUNA taşır (kalıcı silmez). Başarıyla taşınanların listesini döner.

    - `allow_delete` False ise hiçbir şey yapılmaz ve DeletionDisabled fırlatılır.
    - Korunan sistem yollarına dokunulmaz (ProtectedPathError).
    - Çağıran arayüz, bu fonksiyondan ÖNCE kullanıcı onayı almak zorundadır.
    """
    if not allow_delete:
        raise DeletionDisabled("Silme özelliği ayarlarda kapalı.")
    for p in paths:
        if is_protected(p):
            raise ProtectedPathError(f"Korunan yol: {p}")
    try:
        from send2trash import send2trash
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("send2trash kurulu değil; geri dönüşüm kutusu kullanılamıyor.") from exc
    moved = []
    for p in paths:
        send2trash(os.path.abspath(p))
        moved.append(p)
        log.warning("Geri dönüşüm kutusuna taşındı: %s (%s)", p, time.strftime("%Y-%m-%d %H:%M:%S"))
    return moved
