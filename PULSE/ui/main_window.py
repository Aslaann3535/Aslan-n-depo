"""Ana pencere: sol menü, üst durum çubuğu, sayfa geçişleri ve iş parçacığı yaşam döngüsü."""
from __future__ import annotations

import time
from typing import Optional

import psutil
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (QComboBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMainWindow,
                               QStackedWidget, QVBoxLayout, QWidget)

from core.database import Database
from core.logger import get_logger
from core.util import fmt_duration, is_admin, windows_version_string
from core.workers import GpuThread, ProcessThread, SamplerThread, SensorThread, SharedState, TaskRunner
from .cpu_page import CpuPage
from .dashboard import DashboardPage
from .disk_page import DiskPage
from .gpu_page import GpuPage
from .health_page import HealthPage
from .network_page import NetworkPage
from .process_page import ProcessPage
from .ram_page import RamPage
from .startup_page import StartupPage
from .system_page import SystemPage
from .widgets import theme
from .widgets.basic import Chip
from .widgets.icons import make_pixmap
from .widgets.navbar import NavBar

log = get_logger("main")

INTERVALS = [("0,5 sn", 0.5), ("1 sn", 1.0), ("2 sn", 2.0), ("5 sn", 5.0)]


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.setWindowTitle("PULSE — Hardware Monitor")
        self.resize(1360, 860)
        self.setMinimumSize(1020, 660)
        self.shared = SharedState()
        self.runner = TaskRunner(self)
        self._closing = False
        self._last: dict = {}
        self._temp: Optional[float] = None

        self.interval = float(db.get_setting("refresh_interval", 1.0))
        if self.interval not in [v for _, v in INTERVALS]:
            self.interval = 1.0

        root = QWidget(); root.setObjectName("root"); self.setCentralWidget(root)
        outer = QHBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)

        self.pages: list[tuple[str, str, QWidget]] = [
            ("dashboard", "Dashboard", DashboardPage()),
            ("cpu", "CPU", CpuPage()),
            ("gpu", "GPU", GpuPage()),
            ("ram", "RAM", RamPage()),
            ("disk", "Disk", DiskPage()),
            ("network", "Ağ", NetworkPage()),
            ("process", "İşlemler", ProcessPage(self.runner)),
            ("startup", "Başlangıç", StartupPage(self.runner)),
            ("info", "Sistem Bilgisi", SystemPage(self.runner)),
            ("health", "Sistem Sağlığı", HealthPage(self.runner, db)),
        ]
        self.nav = NavBar([(i, t) for i, t, _ in self.pages])
        self.nav.selected.connect(self.switch_page)
        outer.addWidget(self.nav)

        right = QVBoxLayout(); right.setContentsMargins(0, 0, 0, 0); right.setSpacing(0)
        right.addWidget(self._build_topbar())
        self.stack = QStackedWidget()
        for _, _, w in self.pages:
            self.stack.addWidget(w)
        right.addWidget(self.stack, 1)
        wrap = QWidget(); wrap.setLayout(right)
        outer.addWidget(wrap, 1)

        self.nav.select(0, emit=False)
        self._current = 0
        self._apply_interval(self.interval, persist=False)
        self._start_threads()
        self.clock = QTimer(self); self.clock.timeout.connect(self._tick_status); self.clock.start(1000)
        self.stack.currentWidget().on_activated(True)

    # ------------------------------------------------------------ üst çubuk
    def _build_topbar(self) -> QFrame:
        bar = QFrame(); bar.setObjectName("topbar"); bar.setFixedHeight(58)
        lay = QHBoxLayout(bar); lay.setContentsMargins(20, 0, 20, 0); lay.setSpacing(12)
        logo = QLabel(); logo.setPixmap(make_pixmap("pulse", theme.ACCENT_HI, 28))
        title = QLabel("PULSE"); title.setStyleSheet("font-size:20px;font-weight:700;letter-spacing:3px;")
        sub = QLabel("Hardware Monitor"); sub.setObjectName("muted")
        lay.addWidget(logo); lay.addWidget(title); lay.addWidget(sub)
        lay.addStretch(1)
        self.status_chip = Chip("Veri bekleniyor…", theme.MUTED)
        self.os_chip = Chip(windows_version_string(), theme.ACCENT)
        self.admin_chip = Chip("Yönetici" if is_admin() else "Standart kullanıcı",
                               theme.OK if is_admin() else theme.WARN)
        self.admin_chip.setToolTip("Yönetici izni gerektiren işlemler (HKLM başlangıç girdileri, bazı sensörler, "
                                   "korumalı işlemler) standart kullanıcıyla çalışmaz.")
        self.uptime = QLabel(""); self.uptime.setObjectName("muted")
        lay.addWidget(self.status_chip); lay.addWidget(self.admin_chip); lay.addWidget(self.os_chip)
        lay.addWidget(self.uptime)
        lbl = QLabel("Yenileme:"); lbl.setObjectName("muted")
        self.combo = QComboBox()
        for t, v in INTERVALS:
            self.combo.addItem(t, v)
        self.combo.setCurrentIndex([v for _, v in INTERVALS].index(self.interval))
        self.combo.currentIndexChanged.connect(lambda _i: self._apply_interval(self.combo.currentData()))
        lay.addWidget(lbl); lay.addWidget(self.combo)
        return bar

    # ------------------------------------------------------------ iş parçacıkları
    def _start_threads(self) -> None:
        self.sampler = SamplerThread(self.interval, self.db, self.shared)
        self.sampler.sample.connect(self.on_sample)
        self.sensor_thread = SensorThread(self.shared)
        self.sensor_thread.updated.connect(self.on_sensors)
        self.gpu_thread = GpuThread(self.interval, self.shared)
        self.gpu_thread.gpu.connect(self.on_gpu)
        self.proc_thread = ProcessThread(self.interval)
        self.proc_thread.snapshot.connect(self.on_processes)
        self.threads = [self.sampler, self.sensor_thread, self.gpu_thread, self.proc_thread]
        for t in self.threads:
            t.start()

    def _apply_interval(self, sec: float, persist: bool = True) -> None:
        self.interval = float(sec)
        for _, _, w in self.pages:
            w.set_interval(self.interval)
        if hasattr(self, "sampler"):
            self.sampler.interval = self.interval; self.sampler.kick()
            self.gpu_thread.interval = self.interval; self.gpu_thread.kick()
            self.proc_thread.interval = self.interval; self.proc_thread.poke()
        if persist:
            self.db.set_setting("refresh_interval", self.interval)

    # ------------------------------------------------------------ veri dağıtımı
    def on_sample(self, s: dict) -> None:
        if "static" in s:
            for _, _, w in self.pages:
                w.on_static(s)
            return
        self._last = s
        for _, _, w in self.pages:
            w.on_sample(s)
        self._update_status(s)

    def on_sensors(self, s: dict) -> None:
        self._temp = s.get("cpu_temp")
        for _, _, w in self.pages:
            w.on_sensors(s)

    def on_gpu(self, g: dict) -> None:
        for _, _, w in self.pages:
            w.on_gpu(g)

    def on_processes(self, rows: list, meta: dict) -> None:
        for _, _, w in self.pages:
            w.on_processes(rows, meta)

    def _update_status(self, s: dict) -> None:
        cpu, ram = s["cpu"]["percent"], s["ram"]["percent"]
        if self._temp is not None and self._temp >= 90:
            self.status_chip.set(f"Sıcaklık yüksek ({self._temp:.0f} °C)", theme.BAD)
        elif cpu >= 90 or ram >= 90:
            self.status_chip.set("Yüksek yük", theme.BAD)
        elif cpu >= 70 or ram >= 80:
            self.status_chip.set("Orta yük", theme.WARN)
        else:
            self.status_chip.set("Sistem normal", theme.OK)

    def _tick_status(self) -> None:
        self.uptime.setText("Açık: " + fmt_duration(time.time() - psutil.boot_time()))

    # ------------------------------------------------------------ sayfa geçişi
    def switch_page(self, index: int) -> None:
        if index == self._current:
            return
        self.stack.currentWidget().on_activated(False)
        self._current = index
        self.proc_thread.active = isinstance(self.pages[index][2], ProcessPage)
        self.proc_thread.poke()
        self.stack.setCurrentIndex(index)
        page = self.stack.currentWidget()
        page.on_activated(True)
        eff = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", page)
        anim.setDuration(220); anim.setStartValue(0.0); anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda p=page: p.setGraphicsEffect(None))
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        self._anim = anim

    # ------------------------------------------------------------ kapanış
    def shutdown_threads(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.clock.stop()
        for t in self.threads:
            t.stop()
        for t in self.threads:
            if not t.wait(8000):
                log.error("İş parçacığı zamanında durmadı: %s", t.objectName())
                t.terminate(); t.wait(1000)
        self.runner.shutdown()
        log.info("Tüm iş parçacıkları sonlandırıldı")

    def closeEvent(self, e: QCloseEvent) -> None:
        self.shutdown_threads()
        try:
            self.db.set_setting("refresh_interval", self.interval)
            self.db.prune(30)
        finally:
            self.db.close()
        super().closeEvent(e)
