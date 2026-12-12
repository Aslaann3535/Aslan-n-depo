"""Geçmiş ve raporlama: kayıtlı taramalar, karşılaştırma, depolama eğilimi, JSON/CSV dışa aktarma."""
from __future__ import annotations

import logging
import os
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
                               QMessageBox, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import reports
from core.formatting import human_duration, human_size, human_time

from . import theme
from .context import AppContext
from .i18n import t
from .widgets import icons
from .widgets.charts import TrendChart
from .widgets.common import ChipGroup, Panel, button, make_label, page_header

log = logging.getLogger(__name__)


def _signed(n: int) -> str:
    return ("+" if n > 0 else "−" if n < 0 else "") + human_size(abs(n))


class CompareDialog(QDialog):
    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tarama karşılaştırması")
        self.resize(900, 640)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(14)
        old, new = data["old"], data["new"]
        lay.addWidget(make_label("Tarama karşılaştırması", "title"))
        if not data["same_root"]:
            lay.addWidget(make_label("Uyarı: iki tarama farklı klasörlere ait; yol bazlı farklar anlamlı olmayabilir.", "muted", wrap=True))
        head = Panel(margins=(18, 14, 18, 14))
        row = QHBoxLayout()
        row.setSpacing(40)
        for title, s in (("ESKİ", old), ("YENİ", new)):
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(make_label(title, "eyebrow"))
            v = make_label(human_size(s["total_size"]), "mono")
            f = theme.mono_font(14)
            f.setBold(True)
            v.setFont(f)
            col.addWidget(v)
            col.addWidget(make_label(f"{human_time(s['started_at'])} · {s['file_count']:,} dosya".replace(",", "."), "muted"))
            col.addWidget(make_label(s["root"], "faint"))
            row.addLayout(col)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(make_label("DEĞİŞİM", "eyebrow"))
        v = make_label(_signed(data["total_delta"]), "mono")
        f = theme.mono_font(14)
        f.setBold(True)
        v.setFont(f)
        col.addWidget(v)
        col.addWidget(make_label(f"{data['file_delta']:+,} dosya".replace(",", "."), "muted"))
        row.addLayout(col)
        row.addStretch(1)
        head.body.addLayout(row)
        lay.addWidget(head)

        self.chips = ChipGroup(["Klasörler", "Dosya türleri", "Yeni büyük dosyalar", "Kaybolan büyük dosyalar"])
        lay.addWidget(self.chips)
        stack = QStackedWidget()
        stack.addWidget(self._table(["Klasör", "Eski", "Yeni", "Fark"], [
            (d["key"], human_size(d["old"]), human_size(d["new"]), _signed(d["delta"])) for d in data["dirs"][:500]]))
        stack.addWidget(self._table(["Tür", "Eski", "Yeni", "Fark"], [
            (d["key"], human_size(d["old"]), human_size(d["new"]), _signed(d["delta"])) for d in data["exts"][:200]]))
        stack.addWidget(self._table(["Dosya", "", "", "Boyut"], [
            (f["path"], "", "", human_size(f["size"])) for f in data["new_files"]]))
        stack.addWidget(self._table(["Dosya", "", "", "Boyut"], [
            (f["path"], "", "", human_size(f["size"])) for f in data["removed_files"]]))
        self.chips.changed.connect(stack.setCurrentIndex)
        panel = Panel(margins=(6, 6, 6, 6))
        panel.body.addWidget(stack)
        lay.addWidget(panel, 1)
        r = QHBoxLayout()
        r.addStretch(1)
        close = button("Kapat", "primary")
        close.clicked.connect(self.accept)
        r.addWidget(close)
        lay.addLayout(r)

    @staticmethod
    def _table(headers: list[str], rows: list[tuple]) -> QTableWidget:
        tb = QTableWidget(len(rows), len(headers))
        tb.setHorizontalHeaderLabels(headers)
        tb.verticalHeader().setVisible(False)
        tb.setShowGrid(False)
        tb.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tb.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tb.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 3):
            tb.setColumnWidth(c, 110)
        for r, vals in enumerate(rows):
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    it.setFont(theme.mono_font(9))
                tb.setItem(r, c, it)
            tb.setRowHeight(r, 30)
        return tb


class HistoryPage(QWidget):
    openInAnalysis = Signal(int)

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Page")
        self._scans: list[dict] = []
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(16)
        head, _ = page_header(t("Geçmiş"), "Kayıtlı taramalar, depolama eğilimi, karşılaştırma ve dışa aktarma.")
        root.addWidget(head)

        chart = Panel("Depolama değişimi", margins=(16, 14, 16, 10))
        self.series_combo = QComboBox()
        self.series_combo.setMinimumWidth(320)
        chart.add_header_widget(self.series_combo)
        self.trend = TrendChart()
        self.trend.setMinimumHeight(220)
        chart.body.addWidget(self.trend, 1)
        root.addWidget(chart, 3)

        panel = Panel("Kayıtlı taramalar", margins=(8, 14, 8, 10))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tarih", "Kaynak", "Boyut", "Dosya", "Süre", "Durum"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c, w in ((0, 140), (2, 100), (3, 90), (4, 90), (5, 100)):
            self.table.setColumnWidth(c, w)
        panel.body.addWidget(self.table, 1)
        bar = QHBoxLayout()
        bar.setContentsMargins(10, 4, 10, 0)
        bar.setSpacing(8)
        c = theme.current()
        self.open_btn = button("Analizde Aç", "", icons.icon("analysis", c["text"], 16))
        self.cmp_btn = button(t("Karşılaştır"), "primary", icons.icon("compare", "#FFFFFF", 16),
                              "Karşılaştırmak için tam 2 tarama seçin")
        self.json_btn = button("JSON", "", icons.icon("export", c["text"], 16), "Seçili taramayı JSON olarak dışa aktar")
        self.csv_btn = button("CSV", "", icons.icon("export", c["text"], 16), "Seçili taramayı CSV olarak dışa aktar")
        self.del_btn = button("Kaydı Sil", "danger", tooltip="Yalnızca geçmiş kaydını siler; diskteki dosyalara dokunmaz.")
        self.count = make_label("", "muted")
        bar.addWidget(self.count)
        bar.addStretch(1)
        for b in (self.open_btn, self.cmp_btn, self.json_btn, self.csv_btn, self.del_btn):
            bar.addWidget(b)
        panel.body.addLayout(bar)
        root.addWidget(panel, 4)

        self.table.itemSelectionChanged.connect(self._sel)
        self.series_combo.currentIndexChanged.connect(self._plot)
        self.open_btn.clicked.connect(self._open)
        self.cmp_btn.clicked.connect(self._compare)
        self.json_btn.clicked.connect(lambda: self._export("json"))
        self.csv_btn.clicked.connect(lambda: self._export("csv"))
        self.del_btn.clicked.connect(self._delete)
        self.table.doubleClicked.connect(lambda *_: self._open())
        ctx.data_changed.connect(self.refresh)
        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def on_theme_changed(self) -> None:
        self.trend.redraw()

    # ----------------------------------------------------------------- veri
    def refresh(self) -> None:
        sel_ids = set(self._selected_ids())
        self._scans = self.ctx.db.list_scans(500)
        self.table.setRowCount(len(self._scans))
        for r, s in enumerate(self._scans):
            vals = [human_time(s["started_at"]), s["root"], human_size(s["total_size"]),
                    f"{s['file_count']:,}".replace(",", "."), human_duration(s["duration"]),
                    "Tamamlandı" if s["status"] == "completed" else "İptal"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c in (2, 3, 4):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    it.setFont(theme.mono_font(9))
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, s["id"])
                self.table.setItem(r, c, it)
            self.table.setRowHeight(r, 32)
            if s["id"] in sel_ids:
                self.table.selectRow(r)
        self.count.setText(f"{len(self._scans)} kayıt")
        self._refresh_series()
        self._sel()

    def _refresh_series(self) -> None:
        keep = self.series_combo.currentData()
        self.series_combo.blockSignals(True)
        self.series_combo.clear()
        for mp in self.ctx.db.snapshot_mountpoints():
            self.series_combo.addItem(f"Disk kullanımı — {mp}", ("disk", mp))
        for r in self.ctx.db.scan_roots():
            self.series_combo.addItem(f"Taranan boyut — {r}", ("scan", r))
        if keep is not None:
            for i in range(self.series_combo.count()):
                if self.series_combo.itemData(i) == keep:
                    self.series_combo.setCurrentIndex(i)
                    break
        self.series_combo.blockSignals(False)
        self._plot()

    def _plot(self) -> None:
        data = self.series_combo.currentData()
        if not data:
            self.trend.set_series([], "Henüz kayıt yok — bir tarama yapın")
            return
        kind, key = data
        if kind == "disk":
            hist = self.ctx.db.disk_history(key)
            series = [("Kullanılan", [(h["ts"], h["used"]) for h in hist])]
            msg = "Disk anlık görüntüleri saatte en fazla bir kez alınır; eğilim için birkaç kayıt gerekir"
            if hist and hist[0]["total"]:
                series.append(("Toplam", [(h["ts"], h["total"]) for h in hist]))
        else:
            hist = self.ctx.db.root_history(key)
            series = [("Taranan boyut", [(h["ts"], h["total_size"]) for h in hist])]
            msg = "Veri yok"
        self.trend.set_series(series, msg)

    # ------------------------------------------------------------- seçim/işlem
    def _selected_ids(self) -> list[int]:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        out = []
        for r in rows:
            it = self.table.item(r, 0)
            if it is not None:
                out.append(it.data(Qt.ItemDataRole.UserRole))
        return out

    def _sel(self) -> None:
        n = len(self._selected_ids())
        self.open_btn.setEnabled(n == 1)
        self.cmp_btn.setEnabled(n == 2)
        self.json_btn.setEnabled(n == 1)
        self.csv_btn.setEnabled(n == 1)
        self.del_btn.setEnabled(n >= 1)

    def _open(self) -> None:
        ids = self._selected_ids()
        if len(ids) == 1:
            self.openInAnalysis.emit(ids[0])

    def _compare(self) -> None:
        ids = self._selected_ids()
        if len(ids) != 2:
            return
        a, b = sorted(ids, key=lambda i: self.ctx.db.get_scan(i)["started_at"])
        try:
            data = self.ctx.db.compare_scans(a, b)
        except KeyError:
            QMessageBox.warning(self, "Bulunamadı", "Tarama kaydı bulunamadı.")
            return
        CompareDialog(data, self).exec()

    def _export(self, fmt: str) -> None:
        ids = self._selected_ids()
        if len(ids) != 1:
            return
        s = self.ctx.db.get_scan(ids[0])
        stamp = time.strftime("%Y%m%d-%H%M", time.localtime(s["started_at"]))
        name = f"filescope-rapor-{stamp}.{fmt}"
        path, _ = QFileDialog.getSaveFileName(self, "Raporu dışa aktar", os.path.join(os.path.expanduser("~"), name),
                                              "JSON (*.json)" if fmt == "json" else "CSV (*.csv)")
        if not path:
            return
        if not path.lower().endswith("." + fmt):
            path += "." + fmt
        try:
            out = reports.export_report(self.ctx.db, ids[0], path)
        except Exception as exc:  # noqa: BLE001
            log.exception("Dışa aktarma başarısız")
            QMessageBox.critical(self, "Dışa aktarılamadı", str(exc))
            return
        QMessageBox.information(self, "Dışa aktarıldı", f"Rapor kaydedildi:\n{out}")

    def _delete(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        r = QMessageBox.question(self, "Kayıt silinsin mi?",
                                 f"{len(ids)} tarama kaydı geçmişten silinecek.\n"
                                 "Diskteki dosyalarınıza dokunulmaz.")
        if r != QMessageBox.StandardButton.Yes:
            return
        for i in ids:
            self.ctx.db.delete_scan(i)
        self.ctx.data_changed.emit()
