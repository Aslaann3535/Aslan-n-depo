"""Büyük dosyalar: boyut filtreleri (100 MB / 500 MB / 1 GB / özel), arama ve sıralama."""
from __future__ import annotations

import os

from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout, QWidget)

from core.disk_analyzer import SIZE_FILTERS, filter_files
from core.file_scanner import ALL_CATEGORIES, FileEntry, ScanResult
from core.formatting import human_size, human_time

from .context import AppContext, ScanOutcome
from .i18n import t
from .widgets import icons
from .widgets.common import ChipGroup, Panel, ProgressStrip, SourcePicker, button, make_label, page_header
from .widgets.dialogs import PropertiesDialog
from .widgets.tables import FileTable, reveal
from . import theme


class LargeFilesPage(QWidget):
    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Page")
        self.files: list[FileEntry] = []
        self.origin = ""
        self.limit_full = False
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(16)
        head, _ = page_header(t("Büyük Dosyalar"), "En çok yer kaplayan dosyalar. Başlıklara tıklayarak ada, boyuta veya konuma göre sıralayın.")
        root.addWidget(head)

        src = Panel(margins=(16, 12, 16, 12))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(make_label("Kaynak", "muted"))
        self.source = SourcePicker()
        row.addWidget(self.source, 1)
        self.scan_btn = button(t("Tara"), "primary", icons.icon("play", "#FFFFFF", 16))
        self.stop_btn = button(t("Durdur"), "", icons.icon("stop", theme.current()["text"], 16))
        self.stop_btn.setEnabled(False)
        row.addWidget(self.scan_btn)
        row.addWidget(self.stop_btn)
        src.body.addLayout(row)
        self.progress = ProgressStrip()
        src.body.addWidget(self.progress)
        self.origin_label = make_label("", "faint")
        src.body.addWidget(self.origin_label)
        root.addWidget(src)

        fil = QHBoxLayout()
        fil.setSpacing(12)
        self.chips = ChipGroup(["100 MB üzeri", "500 MB üzeri", "1 GB üzeri", "Özel"])
        fil.addWidget(self.chips)
        self.custom = QDoubleSpinBox()
        self.custom.setRange(0, 100000)
        self.custom.setDecimals(1)
        self.custom.setValue(50)
        self.unit = QComboBox()
        self.unit.addItems(["MB", "GB", "KB"])
        self.custom.setVisible(False)
        self.unit.setVisible(False)
        fil.addWidget(self.custom)
        fil.addWidget(self.unit)
        self.cat = QComboBox()
        self.cat.addItems([t("Tümü"), *ALL_CATEGORIES])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Ad veya yolda ara…")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(220)
        fil.addStretch(1)
        fil.addWidget(self.cat)
        fil.addWidget(self.search)
        root.addLayout(fil)

        panel = Panel(margins=(8, 8, 8, 12))
        self.table = FileTable()
        panel.body.addWidget(self.table, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(10, 2, 10, 0)
        self.count_label = make_label("", "muted")
        foot.addWidget(self.count_label)
        foot.addStretch(1)
        self.reveal_btn = button("Konumu Aç", "", icons.icon("open", theme.current()["text"], 16))
        self.props_btn = button("Özellikler", "", icons.icon("info", theme.current()["text"], 16))
        foot.addWidget(self.reveal_btn)
        foot.addWidget(self.props_btn)
        panel.body.addLayout(foot)
        root.addWidget(panel, 1)

        self.chips.changed.connect(self._chip_changed)
        for w in (self.custom,):
            w.valueChanged.connect(self.apply)
        self.unit.currentIndexChanged.connect(self.apply)
        self.cat.currentIndexChanged.connect(self.apply)
        self.search.textChanged.connect(self.apply)
        self.scan_btn.clicked.connect(self.start_scan)
        self.stop_btn.clicked.connect(self._stop)
        self.reveal_btn.clicked.connect(self._reveal)
        self.props_btn.clicked.connect(self._props)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._sel())
        ctx.tasks.started.connect(self._on_started)
        ctx.tasks.progress.connect(lambda k, p: self.progress.update_scan(p) if k == "scan" else None)
        ctx.tasks.finished.connect(lambda *_: self._release())
        ctx.scan_finished.connect(self._on_finished)
        ctx.tasks.failed.connect(self._on_failed)

        latest = ctx.db.latest_scan()
        if latest:
            res = ctx.db.load_result(latest["id"])
            if res:
                self.set_result(res, f"Son kayıtlı tarama: {latest['root']} · {human_time(latest['started_at'])}")
        self._sel()

    def on_theme_changed(self) -> None:
        c = theme.current()
        self.stop_btn.setIcon(icons.icon("stop", c["text"], 16))
        self.reveal_btn.setIcon(icons.icon("open", c["text"], 16))
        self.props_btn.setIcon(icons.icon("info", c["text"], 16))

    # ------------------------------------------------------------------ veri
    def set_result(self, res: ScanResult, origin: str) -> None:
        self.files = res.top_files
        self.origin = origin
        self.limit_full = len(res.top_files) >= int(res.options.get("top_files_limit", 10**9) or 10**9) \
            if res.options else False
        self.origin_label.setText(origin)
        self.apply()

    def min_size(self) -> int:
        i = self.chips.index
        if i < 3:
            return list(SIZE_FILTERS.values())[i]
        mult = {"MB": 1 << 20, "GB": 1 << 30, "KB": 1 << 10}[self.unit.currentText()]
        return int(self.custom.value() * mult)

    def _chip_changed(self, i: int) -> None:
        custom = i == 3
        self.custom.setVisible(custom)
        self.unit.setVisible(custom)
        self.apply()

    def apply(self) -> None:
        cat = self.cat.currentText()
        shown = filter_files(self.files, min_size=self.min_size(),
                             category=None if cat == t("Tümü") else cat, name_contains=self.search.text())
        self.table.set_files(shown)
        total = sum(f.size for f in shown)
        note = ""
        if self.limit_full and self.files and self.min_size() < self.files[-1].size:
            note = f"   ·   liste en büyük {len(self.files)} dosyayla sınırlı (Ayarlar'dan artırılabilir)"
        if not self.files:
            self.count_label.setText("Henüz veri yok — bir klasör seçip “Tara”ya basın.")
        else:
            self.count_label.setText(f"{len(shown)} dosya   ·   toplam {human_size(total)}{note}")
        self._sel()

    # ------------------------------------------------------------------ tarama
    def start_scan(self) -> None:
        path = self.source.path()
        if not path or not os.path.isdir(path):
            QMessageBox.warning(self, "Kaynak yok", "Geçerli bir disk veya klasör seçin.")
            return
        if not self.ctx.start_scan(path):
            QMessageBox.information(self, "Meşgul", "Başka bir işlem çalışıyor. Bitmesini bekleyin veya durdurun.")

    def _stop(self) -> None:
        self.ctx.tasks.cancel()
        self.stop_btn.setEnabled(False)

    def _on_started(self, kind: str, label: str) -> None:
        self.scan_btn.setEnabled(False)
        self.source.setEnabled(False)
        if kind == "scan":
            self.stop_btn.setEnabled(True)
            self.progress.start("Başlatılıyor…")

    def _release(self) -> None:
        self.scan_btn.setEnabled(True)
        self.source.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress.stop()

    def _on_failed(self, kind: str, msg: str) -> None:
        self._release()

    def _on_finished(self, outcome: ScanOutcome) -> None:
        r = outcome.result
        tag = "Kısmi sonuç (tarama iptal edildi)" if r.status == "cancelled" else "Son tarama"
        self.set_result(r, f"{tag}: {r.root} · {human_time(r.started_at)}")

    # ----------------------------------------------------------------- eylemler
    def _sel(self) -> None:
        has = bool(self.table.selected_paths())
        self.reveal_btn.setEnabled(has)
        self.props_btn.setEnabled(has)

    def _reveal(self) -> None:
        p = self.table.selected_paths()
        if p:
            reveal(self, p[0])

    def _props(self) -> None:
        p = self.table.selected_paths()
        if p:
            PropertiesDialog(p[0], self).exec()
