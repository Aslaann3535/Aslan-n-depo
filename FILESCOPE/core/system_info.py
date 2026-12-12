"""Gerçek sistemden disk ve sistem bilgisi (psutil)."""
from __future__ import annotations

import logging
import os
import platform
import shutil
from dataclasses import dataclass

import psutil

log = logging.getLogger(__name__)

_PSEUDO_FS = {"squashfs", "tmpfs", "devtmpfs", "overlay", "proc", "sysfs", "cgroup", "cgroup2",
              "autofs", "fuse.lxcfs", "ramfs", "iso9660", "udf"}


@dataclass(frozen=True)
class DiskInfo:
    device: str
    mountpoint: str
    fstype: str
    total: int
    used: int
    free: int
    removable: bool = False

    @property
    def percent(self) -> float:
        return (self.used / self.total * 100.0) if self.total else 0.0

    @property
    def name(self) -> str:
        mp = self.mountpoint
        return mp if os.name == "nt" else (mp or self.device)


def list_disks(include_pseudo: bool = False) -> list[DiskInfo]:
    """Bağlı diskleri/bölümleri kullanım bilgisiyle döndürür."""
    disks: dict[str, DiskInfo] = {}
    try:
        parts = psutil.disk_partitions(all=False)
    except Exception:  # noqa: BLE001
        log.exception("disk_partitions başarısız")
        parts = []
    for p in parts:
        opts = (p.opts or "").lower()
        if "cdrom" in opts and os.name == "nt":
            continue
        if not include_pseudo and p.fstype.lower() in _PSEUDO_FS and os.name != "nt":
            # Gerçek bir kök dosya sistemi overlay olabilir; yalnızca '/' ise tut.
            if p.mountpoint != "/":
                continue
        try:
            u = shutil.disk_usage(p.mountpoint)
        except (PermissionError, FileNotFoundError, OSError) as exc:
            log.info("Disk kullanımı okunamadı %s: %s", p.mountpoint, exc)
            continue
        if u.total <= 0:
            continue
        key = p.device or p.mountpoint
        if key in disks and len(disks[key].mountpoint) <= len(p.mountpoint):
            continue
        disks[key] = DiskInfo(
            device=p.device, mountpoint=p.mountpoint, fstype=p.fstype,
            total=u.total, used=u.used, free=u.free, removable="removable" in opts,
        )
    result = sorted(disks.values(), key=lambda d: d.mountpoint)
    if not result:  # son çare: çalışma dizininin diski
        try:
            anchor = os.path.abspath(os.sep)
            u = shutil.disk_usage(anchor)
            result = [DiskInfo(anchor, anchor, "?", u.total, u.used, u.free)]
        except OSError:
            pass
    return result


def disk_for_path(path: str, disks: list[DiskInfo] | None = None) -> DiskInfo | None:
    """Yolun bulunduğu diski (en uzun bağlama noktası eşleşmesi) bulur."""
    disks = disks if disks is not None else list_disks()
    p = os.path.normcase(os.path.abspath(path))
    best = None
    for d in disks:
        mp = os.path.normcase(os.path.abspath(d.mountpoint))
        if p == mp or p.startswith(mp.rstrip(os.sep) + os.sep):
            if best is None or len(mp) > len(os.path.normcase(os.path.abspath(best.mountpoint))):
                best = d
    return best


def system_summary() -> dict:
    vm = psutil.virtual_memory()
    return {
        "os": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "cpu_count": psutil.cpu_count(logical=True),
        "ram_total": vm.total,
        "ram_available": vm.available,
        "python": platform.python_version(),
    }


def process_memory_mb() -> float:
    """Bu işlemin RSS bellek kullanımı (MB)."""
    return psutil.Process().memory_info().rss / (1024 * 1024)
