"""Görüntüleme yardımcıları."""
from __future__ import annotations

import time

_UNITS = ("B", "KB", "MB", "GB", "TB", "PB")


def human_size(n: float, precision: int = 1) -> str:
    n = float(n)
    if n < 0:
        return "-" + human_size(-n, precision)
    i = 0
    while n >= 1024 and i < len(_UNITS) - 1:
        n /= 1024
        i += 1
    if i == 0:
        return f"{int(n)} B"
    return f"{n:.{precision}f} {_UNITS[i]}"


def human_duration(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.1f} sn"
    m, s = divmod(int(seconds), 60)
    if m < 60:
        return f"{m} dk {s:02d} sn"
    h, m = divmod(m, 60)
    return f"{h} sa {m:02d} dk"


def human_time(ts: float | None) -> str:
    if not ts:
        return "—"
    return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts))


def parse_size(text: str) -> int:
    """'1.5 GB', '300mb', '2048' -> bayt. Geçersizse ValueError."""
    t = text.strip().upper().replace(",", ".")
    mult = {"B": 1, "KB": 1 << 10, "MB": 1 << 20, "GB": 1 << 30, "TB": 1 << 40}
    for unit in sorted(mult, key=len, reverse=True):
        if t.endswith(unit):
            return int(float(t[: -len(unit)].strip()) * mult[unit])
    return int(float(t))
