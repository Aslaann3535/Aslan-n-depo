"""CPU ölçümü: model, kullanım, frekans, çekirdek bilgisi."""
from __future__ import annotations

import platform
from typing import Any, Optional

import psutil

from .util import IS_WINDOWS


def cpu_model() -> str:
    if IS_WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


class CpuMonitor:
    def __init__(self) -> None:
        self.model = cpu_model()
        self.physical = psutil.cpu_count(logical=False)
        self.logical = psutil.cpu_count(logical=True)
        psutil.cpu_percent(percpu=True)  # ilk çağrı referans ölçümü

    def sample(self) -> dict[str, Any]:
        per = psutil.cpu_percent(percpu=True)
        total = sum(per) / len(per) if per else 0.0
        freq = None
        fmax = None
        try:
            f = psutil.cpu_freq()
            if f:
                freq = f.current or None
                fmax = f.max or None
        except Exception:
            pass
        return {"percent": total, "per_core": per, "freq_mhz": freq, "freq_max_mhz": fmax,
                "process_count": len(psutil.pids())}

    def static_info(self) -> dict[str, Any]:
        return {"model": self.model, "physical": self.physical, "logical": self.logical}
