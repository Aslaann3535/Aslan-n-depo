"""Disk kapasitesi ve okuma/yazma hızları."""
from __future__ import annotations

import time
from typing import Any

import psutil

from .logger import get_logger
from .util import IS_WINDOWS, RateCounter

log = get_logger("disk")
_PSEUDO_FS = {"tmpfs", "devtmpfs", "squashfs", "overlay", "proc", "sysfs", "cgroup", "cgroup2",
              "devpts", "mqueue", "tracefs", "debugfs", "securityfs", "fuse.lxcfs", "autofs"}


class DiskMonitor:
    def __init__(self) -> None:
        self._read = RateCounter()
        self._write = RateCounter()
        self._per: dict[str, tuple[RateCounter, RateCounter]] = {}
        self._parts: list[psutil._common.sdiskpart] = []
        self._parts_ts = 0.0

    def _partitions(self):
        # Bağlantısı kopmuş ağ sürücüleri listelemeyi yavaşlatabilir; 15 sn önbellek.
        if time.monotonic() - self._parts_ts > 15 or not self._parts:
            try:
                parts = psutil.disk_partitions(all=False)
            except Exception:
                log.exception("Bölümler listelenemedi")
                parts = []
            out = []
            for p in parts:
                if IS_WINDOWS and ("cdrom" in p.opts.lower() or not p.fstype):
                    continue
                if p.fstype in _PSEUDO_FS:
                    continue
                out.append(p)
            self._parts, self._parts_ts = out, time.monotonic()
        return self._parts

    def sample(self) -> dict[str, Any]:
        parts = []
        seen = set()
        for p in self._partitions():
            if p.device in seen:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except (PermissionError, OSError):
                continue
            seen.add(p.device)
            parts.append({"device": p.device, "mount": p.mountpoint, "fstype": p.fstype,
                          "total": u.total, "used": u.used, "free": u.free, "percent": u.percent})
        read_bps = write_bps = 0.0
        per_disk: dict[str, dict[str, float]] = {}
        try:
            io = psutil.disk_io_counters()
            if io:
                read_bps = self._read.update(io.read_bytes)
                write_bps = self._write.update(io.write_bytes)
            for name, c in (psutil.disk_io_counters(perdisk=True) or {}).items():
                rc, wc = self._per.setdefault(name, (RateCounter(), RateCounter()))
                per_disk[name] = {"read": rc.update(c.read_bytes), "write": wc.update(c.write_bytes)}
        except Exception:
            log.exception("Disk IO okunamadı")
        return {"partitions": parts, "read_bps": read_bps, "write_bps": write_bps, "per_disk": per_disk}
