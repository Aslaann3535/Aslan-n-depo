"""Ağ hızı, toplam veri ve arayüz bilgileri."""
from __future__ import annotations

import socket
import time
from typing import Any

import psutil

from .logger import get_logger
from .util import RateCounter

log = get_logger("net")


class NetworkMonitor:
    def __init__(self) -> None:
        self._down = RateCounter()
        self._up = RateCounter()
        self._per: dict[str, tuple[RateCounter, RateCounter]] = {}
        c = psutil.net_io_counters()
        self._start_recv, self._start_sent = c.bytes_recv, c.bytes_sent  # oturum başlangıcı
        self._meta: dict[str, dict] = {}
        self._meta_ts = 0.0

    def _interface_meta(self) -> dict[str, dict]:
        if time.monotonic() - self._meta_ts > 10 or not self._meta:
            meta: dict[str, dict] = {}
            try:
                stats = psutil.net_if_stats()
                for name, addrs in psutil.net_if_addrs().items():
                    ipv4 = [a.address for a in addrs if a.family == socket.AF_INET]
                    mac = next((a.address for a in addrs if a.family == psutil.AF_LINK), "")
                    st = stats.get(name)
                    meta[name] = {"ipv4": ", ".join(ipv4), "mac": mac,
                                  "up": bool(st and st.isup), "speed_mbps": st.speed if st else 0}
            except Exception:
                log.exception("Arayüz bilgisi okunamadı")
            self._meta, self._meta_ts = meta, time.monotonic()
        return self._meta

    def sample(self) -> dict[str, Any]:
        tot = psutil.net_io_counters()
        down = self._down.update(tot.bytes_recv)
        up = self._up.update(tot.bytes_sent)
        meta = self._interface_meta()
        ifaces = []
        for name, c in psutil.net_io_counters(pernic=True).items():
            rc, sc = self._per.setdefault(name, (RateCounter(), RateCounter()))
            m = meta.get(name, {})
            ifaces.append({"name": name, "down": rc.update(c.bytes_recv), "up": sc.update(c.bytes_sent),
                           "recv_total": c.bytes_recv, "sent_total": c.bytes_sent,
                           "ipv4": m.get("ipv4", ""), "mac": m.get("mac", ""),
                           "is_up": m.get("up", False), "speed_mbps": m.get("speed_mbps", 0)})
        return {"down_bps": down, "up_bps": up,
                "recv_total_boot": tot.bytes_recv, "sent_total_boot": tot.bytes_sent,
                "recv_session": max(0, tot.bytes_recv - self._start_recv),
                "sent_session": max(0, tot.bytes_sent - self._start_sent),
                "interfaces": ifaces}
