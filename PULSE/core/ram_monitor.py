"""RAM ve sayfa dosyası ölçümü."""
from __future__ import annotations

from typing import Any

import psutil


class RamMonitor:
    def sample(self) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()
        used = vm.total - vm.available  # "kullanılan" = toplam - kullanılabilir (Görev Yöneticisi ile uyumlu)
        return {
            "total": vm.total, "used": used, "available": vm.available,
            "free": getattr(vm, "free", vm.available),
            "percent": vm.percent,
            "swap_total": sw.total, "swap_used": sw.used, "swap_percent": sw.percent,
        }
