"""Ana pencere: gezinti rayı + sayfa yığını + durum çubuğu."""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox, QStatusBar, QWidget

from config import APP_NAME, APP_VERSION
from core.formatting import human_size
from core.system_info import process_memory_mb

from . import theme
from .context import AppContext
from .i18n import t
from .widgets.fadestack import FadeStack
from .widgets.navrail import NavRail

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"{APP_NAME} — Disk ve Dosya Yönetimi")
        self.resize(1360, 860)
        self.setMinimumSize(1040, 680)

        from .analysis import AnalysisPage
        from .dashboard import Dashboard
        from .duplicates import DuplicatesPage
        from .explorer import ExplorerPage
        from .history import HistoryPage
        from .large_files import LargeFilesPage
        from .settings import SettingsPage

        self.dashboard = Dashboard(ctx)
        self.analysis = AnalysisPage(ctx)
        self.duplicates = DuplicatesPage(ctx)
        self.large = LargeFilesPage(ctx)
        self.explorer = ExplorerPage(ctx)
        self.history = HistoryPage(ctx)
        self.settings_page = SettingsPage(ctx)
        self.pages = [self.dashboard, self.analysis, self.duplicates, self.large, self.explorer,
                      self.history, self.settings_page]
        nav = [("dashboard", t("Genel Bakış")), ("analysis", t("Disk Analizi")),
               ("duplicates", t("Yinelenen Dosyalar")), ("large", t("Büyük Dosyalar")),
               ("explorer", t("Dosya Gezgini")), ("history", t("Geçmiş")), ("settings", t("Ayarlar"))]

        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.rail = NavRail(nav)
        self.stack = FadeStack()
        for pg in self.pages:
            self.stack.addWidget(pg)
        lay.addWidget(self.rail)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        for hv in self.findChildren(QHeaderView):
            hv.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.rail.pageRequested.connect(self.go)
        self.rail.set_current(0)

        sb = QStatusBar()
        sb.setSizeGripEnabled(False)
        self.status_text = QLabel(t("Hazır"))
        self.status_text.setContentsMargins(14, 0, 0, 0)
        self.status_mem = QLabel("")
        self.status_mem.setProperty("role", "faint")
        self.status_mem.setContentsMargins(0, 0, 14, 0)
        sb.addWidget(self.status_text, 1)
        sb.addPermanentWidget(self.status_mem)
        self.setStatusBar(sb)

        ctx.tasks.started.connect(self._on_started)
        ctx.tasks.progress.connect(self._on_progress)
        ctx.tasks.finished.connect(self._on_done)
        ctx.tasks.failed.connect(lambda k, m: self.status_text.setText(f"Hata: {m}"))
        ctx.settings_changed.connect(self._settings_changed)

        self.dashboard.analyzeRequested.connect(self._analyze)
        self.history.openInAnalysis.connect(self._open_scan_in_analysis)
        self.settings_page.themeChanged.connect(self.apply_theme)

        self._mem_timer = QTimer(self)
        self._mem_timer.timeout.connect(self._update_mem)
        self._mem_timer.start(2000)
        self._update_mem()

    # ------------------------------------------------------------------ gezinme
    def go(self, index: int) -> None:
        self.rail.set_current(index)
        self.stack.set_index_animated(index)
        page = self.pages[index]
        if hasattr(page, "on_show"):
            page.on_show()

    def _analyze(self, path: str) -> None:
        self.analysis.set_source(path)
        self.go(1)

    def _open_scan_in_analysis(self, scan_id: int) -> None:
        self.analysis.load_saved(scan_id)
        self.go(1)

    def apply_theme(self) -> None:
        from PySide6.QtWidgets import QApplication
        theme.apply_theme(QApplication.instance(), self.ctx.settings.theme)
        for w in self.findChildren(QWidget):
            w.update()
        for pg in self.pages:
            if hasattr(pg, "on_theme_changed"):
                pg.on_theme_changed()

    def _settings_changed(self) -> None:
        pass

    # ---------------------------------------------------------------- durum çubuğu
    def _on_started(self, kind: str, label: str) -> None:
        what = "Taranıyor" if kind == "scan" else "Yinelenenler aranıyor"
        self.status_text.setText(f"{what}: {label}")

    def _on_progress(self, kind: str, p) -> None:
        if kind == "scan":
            self.status_text.setText(f"Taranıyor · {p.files:,} dosya · {human_size(p.bytes)}".replace(",", "."))
        else:
            self.status_text.setText(f"Yinelenenler aranıyor · {p.stage} · {p.done}/{p.total}")

    def _on_done(self, kind: str, result) -> None:
        st = getattr(result, "status", "completed")
        self.status_text.setText("İşlem iptal edildi" if st == "cancelled" else t("Hazır"))

    def _update_mem(self) -> None:
        self.status_mem.setText(f"RAM: {process_memory_mb():.0f} MB")

    # --------------------------------------------------------------------- kapanış
    def closeEvent(self, event):  # noqa: N802
        if self.ctx.tasks.busy:
            r = QMessageBox.question(self, "İşlem sürüyor",
                                     "Arka planda bir işlem çalışıyor. İptal edip çıkılsın mı?")
            if r != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.explorer.shutdown()
        if not self.ctx.tasks.shutdown():
            log.warning("Arka plan görevi kapanışta zamanında bitmedi")
        self.ctx.db.close()
        event.accept()
