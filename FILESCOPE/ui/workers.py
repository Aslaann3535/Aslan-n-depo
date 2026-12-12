"""Arka plan görevleri (QThread). Arayüz iş parçacığı hiçbir zaman dosya sistemine dokunmaz."""
from __future__ import annotations

import logging
import threading
from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal

log = logging.getLogger(__name__)


class _Job(QThread):
    progress = Signal(object)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, func: Callable, cancel: threading.Event, parent=None):
        super().__init__(parent)
        self._func, self._cancel = func, cancel

    def run(self) -> None:
        try:
            result = self._func(self._cancel, self.progress.emit)
        except Exception as exc:  # noqa: BLE001 - hata günlüğe yazılır, arayüze bildirilir
            log.exception("Arka plan görevi başarısız")
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.done.emit(result)


class TaskManager(QObject):
    """Aynı anda tek ağır görev (tarama / yinelenen arama) çalıştırır; iptali güvenli yönetir."""

    started = Signal(str, str)        # kind, label
    progress = Signal(str, object)    # kind, ilerleme nesnesi
    finished = Signal(str, object)    # kind, sonuç (iptalde kısmi sonuç)
    failed = Signal(str, str)         # kind, hata iletisi

    def __init__(self, parent=None):
        super().__init__(parent)
        self._job: _Job | None = None
        self._cancel = threading.Event()
        self._kind = ""
        self._label = ""
        self._alive: list[_Job] = []

    @property
    def busy(self) -> bool:
        return self._job is not None

    @property
    def kind(self) -> str:
        return self._kind if self.busy else ""

    @property
    def label(self) -> str:
        return self._label if self.busy else ""

    @property
    def cancelling(self) -> bool:
        return self.busy and self._cancel.is_set()

    def run(self, kind: str, label: str, func: Callable) -> bool:
        if self.busy:
            return False
        self._cancel = threading.Event()
        job = _Job(func, self._cancel, self)
        self._job, self._kind, self._label = job, kind, label
        self._alive.append(job)
        job.progress.connect(lambda obj, k=kind: self.progress.emit(k, obj))
        job.done.connect(lambda res, j=job, k=kind: self._complete(j, k, res, None))
        job.failed.connect(lambda msg, j=job, k=kind: self._complete(j, k, None, msg))
        job.finished.connect(lambda j=job: self._reap(j))
        self.started.emit(kind, label)
        job.start()
        return True

    def cancel(self) -> None:
        if self.busy:
            self._cancel.set()

    def shutdown(self, timeout_ms: int = 8000) -> bool:
        """Uygulama kapanırken çağrılır: çalışan görevi iptal eder ve bitmesini bekler."""
        self.cancel()
        ok = True
        for j in list(self._alive):
            ok = j.wait(timeout_ms) and ok
        return ok

    def _complete(self, job: _Job, kind: str, result, error) -> None:
        if self._job is job:
            self._job = None
        if error is not None:
            self.failed.emit(kind, error)
        else:
            self.finished.emit(kind, result)

    def _reap(self, job: _Job) -> None:
        if job in self._alive:
            self._alive.remove(job)
        job.deleteLater()
