"""Ortak yardımcılar: platform, yönetici kontrolü, PowerShell, biçimlendirme, hız sayacı."""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import time
from typing import Any, Optional

from .logger import get_logger

log = get_logger("util")

IS_WINDOWS = sys.platform == "win32"


def is_admin() -> bool:
    """Süreç yönetici (yükseltilmiş) haklarıyla mı çalışıyor?"""
    if IS_WINDOWS:
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
        except Exception:
            return False
    try:
        return os.geteuid() == 0  # type: ignore[attr-defined]
    except AttributeError:
        return False


def windows_version_string() -> str:
    import platform
    if IS_WINDOWS:
        try:
            v = sys.getwindowsversion()  # type: ignore[attr-defined]
            name = "Windows 11" if v.build >= 22000 else f"Windows {platform.release()}"
            return f"{name} (build {v.build})"
        except Exception:
            pass
    return f"{platform.system()} {platform.release()}"


def run_powershell(script: str, timeout: float = 25.0) -> Optional[str]:
    """PowerShell komutu çalıştırır (yalnızca Windows). Hata olursa None."""
    if not IS_WINDOWS:
        return None
    prefix = "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;$ProgressPreference='SilentlyContinue';"
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-Command", prefix + script],
            capture_output=True, text=True, timeout=timeout, encoding="utf-8",
            errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0 and not r.stdout.strip():
            log.warning("PowerShell hata kodu %s: %s", r.returncode, r.stderr.strip()[:300])
            return None
        return r.stdout
    except (subprocess.TimeoutExpired, OSError) as e:
        log.warning("PowerShell çalışmadı: %s", e)
        return None


def run_powershell_json(script: str, timeout: float = 25.0) -> Any:
    out = run_powershell(script, timeout)
    if not out or not out.strip():
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        log.warning("PowerShell JSON çözümlenemedi: %s", out[:200])
        return None


def as_list(x: Any) -> list:
    """PowerShell tek öğeyi nesne, çoklu öğeyi liste döndürür; hepsini listeye çevir."""
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


# ---------------------------------------------------------------- biçimlendirme
def fmt_bytes(n: Optional[float], decimals: int = 1) -> str:
    if n is None:
        return "—"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if abs(n) < 1024.0 or unit == "PB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.{decimals}f} {unit}"
        n /= 1024.0
    return f"{n:.{decimals}f} PB"


def fmt_rate(bps: Optional[float]) -> str:
    if bps is None:
        return "—"
    return fmt_bytes(bps) + "/s"


def fmt_pct(v: Optional[float], decimals: int = 0) -> str:
    return "—" if v is None else f"{v:.{decimals}f}%"


def fmt_freq(mhz: Optional[float]) -> str:
    if mhz is None:
        return "—"
    return f"{mhz / 1000:.2f} GHz" if mhz >= 1000 else f"{mhz:.0f} MHz"


def fmt_temp(c: Optional[float]) -> str:
    return "—" if c is None else f"{c:.0f} °C"


def fmt_duration(seconds: float) -> str:
    seconds = int(seconds)
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    if d:
        return f"{d}g {h}sa {m}dk"
    if h:
        return f"{h}sa {m}dk {s}sn"
    return f"{m}dk {s}sn"


class RateCounter:
    """Artan bir sayaçtan (bayt gibi) saniyedeki hızı hesaplar."""

    def __init__(self) -> None:
        self._last: Optional[tuple[float, float]] = None

    def update(self, value: float, now: Optional[float] = None) -> float:
        now = time.monotonic() if now is None else now
        prev, self._last = self._last, (now, value)
        if prev is None:
            return 0.0
        dt = now - prev[0]
        if dt <= 0:
            return 0.0
        delta = value - prev[1]
        return max(0.0, delta / dt)  # sayaç sıfırlanırsa negatif çıkmasın
