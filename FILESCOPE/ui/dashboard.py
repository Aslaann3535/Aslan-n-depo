"""Ana sayfa: gerçek disk bilgileri, kullanım grafiği, son tarama ve en büyük 10 dosya."""
from __future__ import annotations

import os

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from core.formatting import human_duration, human_size, human_time
from core.system_info import DiskInfo, list_disks, system_summary

from .context import AppContext, ScanOutcome
from .i18n import t
from .widgets import icons
from .widgets.charts import CategoryBars, RingGauge, UsageBar
from .widgets.common import Panel, ProgressStrip, button, make_label, page_header
from .widgets.scroll import scroll_page
from .widgets.tables import FileTable
from . import theme


class DiskRow(QFrame):
    activated = Signal(str)

    def __init__(self, d: DiskInfo, parent=None):
        super().__init__(parent)
        self.mountpoint = d.mountpoint
        self.setCursor(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(6)
        top = QHBoxLayout()
        name = make_label(d.mountpoint, "h2")
        top.addWidget(name)
        top.addWidget(make_label(d.fstype or "", "faint"))
        top.addStretch(1)
        top.addWidget(make_label(f"{human_size(d.used)} / {human_size(d.total)}", "mono"))
        lay.addLayout(top)
        bar = UsageBar()
        bar.set_fraction(d.percent / 100)
        lay.addWidget(bar)
        sub = QHBoxLayout()
        sub.addWidget(make_label(f"%{d.percent:.0f} dolu", "muted"))
        sub.addStretch(1)
        sub.addWidget(make_label(f"{human_size(d.free)} boş", "muted"))
        lay.addLayout(sub)

    def mouseDoubleClickEvent(self, e):  # noqa: N802
        self.activated.emit(self.mountpoint)


class Stat(QWidget):
    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(make_label(label.upper(), "eyebrow"))
        self.value = make_label("—", "h2")
        f = theme.mono_font(15)
        f.setBold(True)
        self.value.setFont(f)
        lay.addWidget(self.value)

    def set(self, text: str) -> None:
        self.value.setText(text)


class Dashboard(QWidget):
    analyzeRequested = Signal(str)

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(18)

        sysinfo = system_summary()
        head, actions = page_header(t("Genel Bakış"),
                                    f"{sysinfo['os']}  ·  {sysinfo['cpu_count']} çekirdek  ·  "
                                    f"{human_size(sysinfo['ram_total'])} RAM")
        self.quick_btn = button(t("Hızlı Tara"), "primary", icons.icon("play", "#FFFFFF", 16))
        self.quick_btn.setToolTip("Varsayılan tarama klasörünü tarar (Ayarlar'dan değiştirilebilir)")
        self.quick_btn.clicked.connect(self._toggle_scan)
        refresh = button("", "ghost", icons.icon("refresh", theme.current()["muted"], 18), "Disk bilgisini yenile")
        refresh.clicked.connect(self.refresh_disks)
        actions.addWidget(refresh)
        actions.addWidget(self.quick_btn)
        root.addWidget(head)

        self.progress = ProgressStrip()
        root.addWidget(self.progress)

        # --- Satır 1: toplam halka + diskler -------------------------------------
        row1 = QHBoxLayout()
        row1.setSpacing(18)
        total_panel = Panel("Depolama")
        body = QHBoxLayout()
        body.setSpacing(22)
        self.ring = RingGauge(thickness=14)
        self.ring.setFixedSize(168, 168)
        body.addWidget(self.ring)
        stats = QVBoxLayout()
        stats.setSpacing(14)
        stats.addStretch(1)
        self.s_total, self.s_used, self.s_free = Stat(t("Toplam")), Stat(t("Kullanılan")), Stat(t("Boş"))
        for s in (self.s_total, self.s_used, self.s_free):
            stats.addWidget(s)
        stats.addStretch(1)
        body.addLayout(stats)
        body.addStretch(1)
        total_panel.body.addLayout(body)
        total_panel.setMinimumWidth(420)
        row1.addWidget(total_panel, 4)

        self.disks_panel = Panel(t("Diskler"))
        self.disks_box = QVBoxLayout()
        self.disks_box.setSpacing(2)
        self.disks_panel.body.addLayout(self.disks_box)
        self.disks_panel.body.addStretch(1)
        row1.addWidget(self.disks_panel, 5)
        root.addLayout(row1)

        # --- Satır 2: kategori dağılımı + son tarama ------------------------------
        row2 = QHBoxLayout()
        row2.setSpacing(18)
        self.cat_panel = Panel("Son taramanın dağılımı (türe göre)")
        self.cats = CategoryBars()
        self.cat_empty = make_label("Henüz tarama yok. “Hızlı Tara” ile ilk taramayı başlatın.", "muted", wrap=True)
        self.cat_panel.body.addWidget(self.cats)
        self.cat_panel.body.addWidget(self.cat_empty)
        row2.addWidget(self.cat_panel, 5)

        self.last_panel = Panel(t("Son Tarama"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        self.last_vals: dict[str, object] = {}
        for i, key in enumerate(["Klasör", "Tarih", "Süre", "Boyut", "Dosya", "Atlanan"]):
            grid.addWidget(make_label(key, "muted"), i, 0)
            v = make_label("—", "mono")
            v.setWordWrap(True)
            grid.addWidget(v, i, 1)
            self.last_vals[key] = v
        grid.setColumnStretch(1, 1)
        self.last_panel.body.addLayout(grid)
        self.last_panel.body.addStretch(1)
        row2.addWidget(self.last_panel, 4)
        root.addLayout(row2)

        # --- Satır 3: en büyük 10 dosya ----------------------------------------------
        top_panel = Panel(t("En Büyük 10 Dosya"), margins=(8, 16, 8, 8))
        self.top_table = FileTable()
        self.top_table.setMinimumHeight(10 * 34 + 40)
        self.top_table.setMaximumHeight(10 * 34 + 44)
        self.top_empty = make_label("Henüz tarama yok.", "muted")
        top_panel.body.addWidget(self.top_table)
        top_panel.body.addWidget(self.top_empty)
        root.addWidget(top_panel)
        root.addStretch(1)

        outer.addWidget(scroll_page(content))

        ctx.tasks.progress.connect(self._on_progress)
        ctx.tasks.started.connect(self._on_started)
        ctx.tasks.finished.connect(lambda *_: self._reset_button())
        ctx.scan_finished.connect(self._on_scan_finished)
        ctx.tasks.failed.connect(self._on_failed)
        ctx.data_changed.connect(self.refresh_last_scan)

        self.timer = QTimer(self)      # disk kullanımı canlı güncellensin
        self.timer.setInterval(15000)
        self.timer.timeout.connect(self.refresh_disks)
        self.timer.start()
        self.refresh_disks()
        self.refresh_last_scan()

    # ------------------------------------------------------------------ diskler
    def refresh_disks(self) -> None:
        disks = list_disks()
        try:
            self.ctx.db.record_disk_snapshots(disks)
        except Exception:  # noqa: BLE001
            pass
        while self.disks_box.count():
            item = self.disks_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, d in enumerate(disks):
            row = DiskRow(d)
            row.activated.connect(self.analyzeRequested.emit)
            self.disks_box.addWidget(row)
            if i < len(disks) - 1:
                line = QFrame()
                line.setObjectName("Hairline")
                self.disks_box.addWidget(line)
        total = sum(d.total for d in disks)
        used = sum(d.used for d in disks)
        free = sum(d.free for d in disks)
        frac = used / total if total else 0
        self.ring.center_text = f"%{frac * 100:.0f}"
        self.ring.sub_text = "dolu"
        self.ring.animate_to(frac)
        self.s_total.set(human_size(total))
        self.s_used.set(human_size(used))
        self.s_free.set(human_size(free))

    # --------------------------------------------------------------- son tarama
    def refresh_last_scan(self) -> None:
        row = self.ctx.db.latest_scan()
        has = row is not None
        self.cats.setVisible(has)
        self.cat_empty.setVisible(not has)
        self.top_table.setVisible(has)
        self.top_empty.setVisible(not has)
        if not has:
            for v in self.last_vals.values():
                v.setText("—")
            return
        sid = row["id"]
        cats: dict[str, list] = {}
        from core.file_scanner import OTHER_CATEGORY
        for e in self.ctx.db.scan_exts(sid):
            c = cats.setdefault(e["category"], [0, 0])
            c[0] += e["count"]
            c[1] += e["size"]
        self.cats.set_rows([(k, v[1], v[0]) for k, v in cats.items() if v[1] > 0])
        self.top_table.set_files(self.ctx.db.scan_files(sid, 10))
        vals = self.last_vals
        vals["Klasör"].setText(row["root"])
        vals["Tarih"].setText(human_time(row["started_at"]))
        vals["Süre"].setText(human_duration(row["duration"]))
        vals["Boyut"].setText(human_size(row["total_size"]))
        vals["Dosya"].setText(f"{row['file_count']:,}".replace(",", "."))
        vals["Atlanan"].setText(f"{row['error_count']} erişilemeyen yol")

    # ------------------------------------------------------------------ tarama
    def _toggle_scan(self) -> None:
        tm = self.ctx.tasks
        if tm.busy:
            if tm.kind == "scan":
                tm.cancel()
                self.quick_btn.setEnabled(False)
                self.quick_btn.setText("Durduruluyor…")
            else:
                QMessageBox.information(self, "Meşgul", "Başka bir işlem çalışıyor.")
            return
        folder = self.ctx.settings.default_scan_folder
        if not os.path.isdir(folder):
            QMessageBox.warning(self, "Klasör bulunamadı",
                                f"Varsayılan tarama klasörü yok:\n{folder}\n\nAyarlar'dan değiştirin.")
            return
        self.ctx.start_scan(folder, "Hızlı tarama")

    def _on_started(self, kind: str, label: str) -> None:
        if kind != "scan":
            self.quick_btn.setEnabled(False)
            return
        self.quick_btn.setText(t("Durdur"))
        self.quick_btn.setIcon(icons.icon("stop", "#FFFFFF", 16))
        self.quick_btn.setEnabled(True)
        self.progress.start("Başlatılıyor…")

    def _on_progress(self, kind: str, obj) -> None:
        if kind == "scan":
            self.progress.update_scan(obj)

    def _reset_button(self) -> None:
        self.quick_btn.setText(t("Hızlı Tara"))
        self.quick_btn.setIcon(icons.icon("play", "#FFFFFF", 16))
        self.quick_btn.setEnabled(True)
        self.progress.stop()

    def _on_scan_finished(self, outcome: ScanOutcome) -> None:
        self.refresh_last_scan()

    def _on_failed(self, kind: str, msg: str) -> None:
        self._reset_button()
        QMessageBox.critical(self, "Tarama başarısız", msg)
