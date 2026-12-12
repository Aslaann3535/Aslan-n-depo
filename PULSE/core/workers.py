"""QThread tabanlı arka plan işçileri. Arayüz iş parçacığı hiçbir zaman donanım okumaz.

Kapanış: stop() olay bayrağını kurar, bekleyen uykular anında uyanır, wait() ile sonlandırılır.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QThread, Signal

from .cpu_monitor import CpuMonitor
from .database import Database
from .disk_monitor import DiskMonitor
from .gpu_monitor import GpuMonitor
from .logger import get_logger
from .network_monitor import NetworkMonitor
from .process_manager import ProcessManager
from .ram_monitor import RamMonitor
from .sensors import read_sensors

log = get_logger("workers")


class SharedState:
    """İşçiler arası küçük, kilitli paylaşım (ör. GPU işçisi son sensör listesini okur)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sensors: dict[str, Any] = {}
        self._gpu_util: Optional[float] = None

    def set_sensors(self, s: dict[str, Any]) -> None:
        with self._lock:
            self._sensors = s

    def sensors(self) -> dict[str, Any]:
        with self._lock:
            return self._sensors

    def set_gpu_util(self, v: Optional[float]) -> None:
        with self._lock:
            self._gpu_util = v

    def gpu_util(self) -> Optional[float]:
        with self._lock:
            return self._gpu_util


class StoppableThread(QThread):
    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._stop_evt = threading.Event()
        self._kick_evt = threading.Event()

    def stop(self) -> None:
        self._stop_evt.set()

    def stopping(self) -> bool:
        return self._stop_evt.is_set()

    def kick(self) -> None:
        """Bekleyen uykuyu erken bitirir (ör. yenileme aralığı değişince)."""
        self._kick_evt.set()

    def nap(self, seconds: float) -> bool:
        """Uyku; durdurma istenirse erken döner ve True verir. kick() uykuyu kısaltır."""
        end = time.monotonic() + max(0.0, seconds)
        self._kick_evt.clear()
        while not self._stop_evt.is_set():
            left = end - time.monotonic()
            if left <= 0 or self._kick_evt.is_set():
                return False
            self._stop_evt.wait(min(0.1, left))
        return True


class SamplerThread(StoppableThread):
    """CPU, RAM, disk, ağ — ayarlanabilir aralıkla. Geçmişi SQLite'a yazar."""
    sample = Signal(dict)

    def __init__(self, interval: float, db: Optional[Database], shared: SharedState,
                 log_every: float = 5.0, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.interval = interval
        self.db = db
        self.shared = shared
        self.log_every = log_every
        self.setObjectName("SamplerThread")

    def run(self) -> None:
        try:
            cpu, ram, disk, net = CpuMonitor(), RamMonitor(), DiskMonitor(), NetworkMonitor()
        except Exception:
            log.exception("Monitörler başlatılamadı")
            return
        self.sample.emit({"static": {"cpu": cpu.static_info()}})
        last_log = 0.0
        high_cpu = 0
        while not self.stopping():
            t0 = time.monotonic()
            try:
                s = {"ts": time.time(), "cpu": cpu.sample(), "ram": ram.sample(),
                     "disk": disk.sample(), "net": net.sample()}
                self.sample.emit(s)
                self._persist(s, t0, last_log)
                if t0 - last_log >= self.log_every:
                    last_log = t0
                high_cpu = high_cpu + 1 if s["cpu"]["percent"] >= 90 else 0
                if high_cpu == 5 and self.db:
                    self.db.add_perf_record("cpu_high", "CPU", s["cpu"]["percent"],
                                            "CPU kullanımı 5 örnek boyunca >= %90")
            except Exception:
                log.exception("Örnekleme hatası")
            if self.nap(self.interval - (time.monotonic() - t0)):
                break

    def _persist(self, s: dict, t0: float, last_log: float) -> None:
        if not self.db or t0 - last_log < self.log_every:
            return
        try:
            self.db.add_usage(s["cpu"]["percent"], s["ram"]["percent"], self.shared.gpu_util(),
                              s["disk"]["read_bps"], s["disk"]["write_bps"],
                              s["net"]["down_bps"], s["net"]["up_bps"])
        except Exception:
            log.exception("Kullanım geçmişi yazılamadı")


class SensorThread(StoppableThread):
    """Sıcaklık sensörleri (PowerShell/WMI yavaş olabilir -> ayrı iş parçacığı, 5 sn)."""
    updated = Signal(dict)

    def __init__(self, shared: SharedState, interval: float = 5.0, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.shared, self.interval = shared, interval
        self.setObjectName("SensorThread")

    def run(self) -> None:
        while not self.stopping():
            t0 = time.monotonic()
            try:
                s = read_sensors()
                self.shared.set_sensors(s)
                self.updated.emit(s)
            except Exception:
                log.exception("Sensör okuma hatası")
            if self.nap(self.interval - (time.monotonic() - t0)):
                break


class GpuThread(StoppableThread):
    gpu = Signal(dict)

    def __init__(self, interval: float, shared: SharedState, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.interval, self.shared = interval, shared
        self.setObjectName("GpuThread")

    def run(self) -> None:
        try:
            mon = GpuMonitor()
        except Exception:
            log.exception("GPU monitörü başlatılamadı")
            self.gpu.emit({"gpus": [], "notes": ["GPU monitörü başlatılamadı (loga bakın)."]})
            return
        try:
            while not self.stopping():
                t0 = time.monotonic()
                try:
                    data = mon.sample(self.shared.sensors().get("sensors"))
                    utils = [g["util"] for g in data["gpus"] if g.get("util") is not None]
                    self.shared.set_gpu_util(max(utils) if utils else None)
                    self.gpu.emit(data)
                except Exception:
                    log.exception("GPU örnekleme hatası")
                if self.nap(max(1.0, self.interval) - (time.monotonic() - t0)):
                    break
        finally:
            mon.shutdown()


class ProcessThread(StoppableThread):
    snapshot = Signal(list, dict)

    def __init__(self, interval: float, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.interval = interval
        self.active = False          # İşlem sayfası görünürken True -> hızlı yenileme
        self._wake = threading.Event()
        self.setObjectName("ProcessThread")

    def poke(self) -> None:
        self._wake.set()

    def run(self) -> None:
        try:
            pm = ProcessManager()
        except Exception:
            log.exception("İşlem yöneticisi başlatılamadı")
            return
        while not self.stopping():
            t0 = time.monotonic()
            try:
                rows, meta = pm.snapshot()
                self.snapshot.emit(rows, meta)
            except Exception:
                log.exception("İşlem listesi hatası")
            wait = max(1.0, self.interval) if self.active else 5.0
            end = t0 + wait
            while not self.stopping() and time.monotonic() < end and not self._wake.is_set():
                self._stop_evt.wait(0.1)
            self._wake.clear()


class _TaskThread(QThread):
    result = Signal(object, bool, object)  # (thread, ok, payload)

    def __init__(self, fn: Callable, args: tuple, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.fn, self.args = fn, args
        self.callback: Optional[Callable] = None
        self.errback: Optional[Callable] = None

    def run(self) -> None:
        try:
            self.result.emit(self, True, self.fn(*self.args))
        except Exception as e:
            log.exception("Arka plan görevi başarısız")
            self.result.emit(self, False, e)


class TaskRunner(QObject):
    """Tek seferlik ağır işleri QThread'de çalıştırır; geri çağrı arayüz iş parçacığında yapılır."""

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._threads: set[_TaskThread] = set()

    def submit(self, fn: Callable, *args, callback: Optional[Callable] = None,
               errback: Optional[Callable] = None) -> None:
        t = _TaskThread(fn, args)
        t.callback, t.errback = callback, errback
        t.result.connect(self._deliver)  # bound method -> ana iş parçacığında çalışır
        t.finished.connect(lambda t=t: self._threads.discard(t))
        self._threads.add(t)
        t.start()

    def _deliver(self, thread: _TaskThread, ok: bool, payload: Any) -> None:
        try:
            if ok and thread.callback:
                thread.callback(payload)
            elif not ok and thread.errback:
                thread.errback(payload)
        except Exception:
            log.exception("Görev geri çağrısı hata verdi")

    def shutdown(self, timeout_ms: int = 5000) -> None:
        for t in list(self._threads):
            t.wait(timeout_ms)
