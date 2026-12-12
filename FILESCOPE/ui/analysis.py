"""Disk analizi: tarama başlat/durdur, klasör ağacı, halka grafiği, tür dağılımı, en büyük dosyalar."""
from __future__ import annotations

import os

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QHeaderView, QHBoxLayout, QMenu, QMessageBox, QSplitter, QStackedWidget, QStyledItemDelegate,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core.disk_analyzer import DirTree
from core.file_scanner import ScanResult
from core.formatting import human_duration, human_size, human_time

from . import theme
from .context import AppContext, ScanOutcome
from .i18n import t
from .widgets import icons
from .widgets.charts import CategoryBars, Sunburst
from .widgets.common import ChipGroup, Panel, ProgressStrip, SourcePicker, button, make_label, page_header
from .widgets.tables import FileTable, reveal

FRAC_ROLE = Qt.ItemDataRole.UserRole + 1
PATH_ROLE = Qt.ItemDataRole.UserRole


class BarDelegate(QStyledItemDelegate):
    """% sütununda ince doluluk çubuğu çizer."""

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        frac = index.data(FRAC_ROLE)
        if frac is None:
            return
        pal = theme.current()
        r = QRectF(option.rect).adjusted(6, 0, -52, 0)
        h = 6
        r.setTop(r.center().y() - h / 2)
        r.setHeight(h)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(pal["surface2"]))
        painter.drawRoundedRect(r, 3, 3)
        painter.setBrush(QColor(pal["accent"]))
        painter.drawRoundedRect(QRectF(r.x(), r.y(), max(3.0, r.width() * min(1.0, frac)), h), 3, 3)
        painter.restore()


class AnalysisPage(QWidget):
    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Page")
        self.result: ScanResult | None = None
        self.tree_model: DirTree | None = None
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(16)

        head, actions = page_header(t("Disk Analizi"), "Bir disk veya klasör seçin; boyutlar gerçek dosya sisteminden hesaplanır.")
        root.addWidget(head)

        src = Panel(margins=(16, 12, 16, 12))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(make_label("Kaynak", "muted"))
        self.source = SourcePicker()
        row.addWidget(self.source, 1)
        self.start_btn = button(t("Taramayı Başlat"), "primary", icons.icon("play", "#FFFFFF", 16))
        self.stop_btn = button(t("Durdur"), "", icons.icon("stop", theme.current()["text"], 16))
        self.stop_btn.setEnabled(False)
        row.addWidget(self.start_btn)
        row.addWidget(self.stop_btn)
        src.body.addLayout(row)
        self.progress = ProgressStrip()
        src.body.addWidget(self.progress)
        root.addWidget(src)

        # özet şeridi
        self.summary = Panel(margins=(18, 12, 18, 12))
        srow = QHBoxLayout()
        srow.setSpacing(36)
        self.sum_labels: dict[str, object] = {}
        for key in ("Toplam boyut", "Dosya", "Klasör", "Süre", "Tarih", "Durum"):
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(make_label(key.upper(), "eyebrow"))
            v = make_label("—", "mono")
            f = theme.mono_font(12)
            f.setBold(True)
            v.setFont(f)
            col.addWidget(v)
            srow.addLayout(col)
            self.sum_labels[key] = v
        srow.addStretch(1)
        self.summary.body.addLayout(srow)
        root.addWidget(self.summary)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = Panel(margins=(8, 12, 8, 8))
        tabs_row = QHBoxLayout()
        tabs_row.setContentsMargins(10, 0, 10, 0)
        self.tabs = ChipGroup([t("Klasörler"), t("Dosyalar")])
        tabs_row.addWidget(self.tabs)
        left.body.addLayout(tabs_row)
        self.pages = QStackedWidget()
        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Klasör", "Boyut", "Kapladığı pay", "Dosya"])
        self.tree.setRootIsDecorated(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setIndentation(18)
        self.tree.setItemDelegateForColumn(2, BarDelegate(self.tree))
        hd = self.tree.header()
        hd.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.setColumnWidth(1, 100)
        self.tree.setColumnWidth(2, 190)
        self.tree.setColumnWidth(3, 80)
        self.tree.itemExpanded.connect(self._expand)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.files = FileTable()
        self.pages.addWidget(self.tree)
        self.pages.addWidget(self.files)
        left.body.addWidget(self.pages, 1)
        split.addWidget(left)

        right = Panel("Halka görünümü", margins=(14, 14, 14, 14))
        self.sun = Sunburst()
        right.body.addWidget(self.sun, 3)
        right.body.addWidget(make_label("TÜRE GÖRE", "eyebrow"))
        self.cats = CategoryBars()
        right.body.addWidget(self.cats, 2)
        right.setMinimumWidth(380)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        root.addWidget(split, 1)

        self.start_btn.clicked.connect(self.start_scan)
        self.stop_btn.clicked.connect(self.stop_scan)
        self.tabs.changed.connect(self.pages.setCurrentIndex)
        self.sun.segmentClicked.connect(self._reveal_in_tree)
        ctx.tasks.started.connect(self._on_started)
        ctx.tasks.progress.connect(self._on_progress)
        ctx.tasks.finished.connect(lambda *_: self._release())
        ctx.scan_finished.connect(self._on_finished)
        ctx.tasks.failed.connect(self._on_failed)

        # Önceki oturumdan kalan son kayıtlı taramayı göster (kalıcılık)
        latest = ctx.db.latest_scan()
        if latest:
            self.load_saved(latest["id"], quiet=True)

    # --------------------------------------------------------------- dış arayüz
    def set_source(self, path: str) -> None:
        self.source.set_path(path)

    def on_theme_changed(self) -> None:
        self.stop_btn.setIcon(icons.icon("stop", theme.current()["text"], 16))
        self.tree.viewport().update()

    def load_saved(self, scan_id: int, quiet: bool = False) -> None:
        res = self.ctx.db.load_result(scan_id)
        if res is None:
            return
        self.source.set_path(res.root, emit=False)
        self.show_result(res, saved=True)

    # ------------------------------------------------------------------ tarama
    def start_scan(self) -> None:
        path = self.source.path()
        if not path or not os.path.isdir(path):
            QMessageBox.warning(self, "Kaynak yok", "Geçerli bir disk veya klasör seçin.")
            return
        if not self.ctx.start_scan(path):
            QMessageBox.information(self, "Meşgul", "Başka bir işlem çalışıyor. Bitmesini bekleyin veya durdurun.")

    def stop_scan(self) -> None:
        self.ctx.tasks.cancel()
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText("Durduruluyor…")

    def _on_started(self, kind: str, label: str) -> None:
        busy = True
        self.start_btn.setEnabled(not busy)
        self.source.setEnabled(not busy)
        if kind == "scan":
            self.stop_btn.setEnabled(True)
            self.stop_btn.setText(t("Durdur"))
            self.progress.start("Başlatılıyor…")

    def _on_progress(self, kind: str, p) -> None:
        if kind == "scan":
            self.progress.update_scan(p)

    def _release(self) -> None:
        self.start_btn.setEnabled(True)
        self.source.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText(t("Durdur"))
        self.progress.stop()

    def _on_failed(self, kind: str, msg: str) -> None:
        self._release()
        QMessageBox.critical(self, "Tarama başarısız", msg)

    def _on_finished(self, outcome: ScanOutcome) -> None:
        self.source.set_path(outcome.result.root, emit=False)
        self.show_result(outcome.result, saved=outcome.scan_id is not None)

    # ----------------------------------------------------------------- sonuç
    def show_result(self, res: ScanResult, saved: bool = False) -> None:
        self.result = res
        self.tree_model = DirTree.from_result(res)
        L = self.sum_labels
        L["Toplam boyut"].setText(human_size(res.total_size))
        L["Dosya"].setText(f"{res.file_count:,}".replace(",", "."))
        L["Klasör"].setText(f"{res.dir_count:,}".replace(",", "."))
        L["Süre"].setText(human_duration(res.duration))
        L["Tarih"].setText(human_time(res.started_at))
        if res.status == "cancelled":
            L["Durum"].setText("İptal edildi (kısmi, kaydedilmedi)")
        else:
            extra = f" · {res.error_count} erişilemeyen yol" if res.error_count else ""
            L["Durum"].setText(("Kayıtlı" if saved else "Tamamlandı (kaydedilmedi)") + extra)
        # ağaç
        self.tree.clear()
        node = self.tree_model.root_node
        item = self._make_item(node.path, node.size, node.files, 1.0, label=res.root)
        self.tree.addTopLevelItem(item)
        self._add_placeholder_if_children(item)
        item.setExpanded(True)
        # grafikler
        segs = self.tree_model.sunburst(max_depth=3, min_fraction=0.012)
        self.sun.set_data(segs, human_size(res.total_size), f"{res.file_count:,} dosya".replace(",", "."))
        cats = res.category_stats()
        self.cats.set_rows([(k, v[1], v[0]) for k, v in cats.items() if v[1] > 0])
        self.files.set_files(res.top_files[:500])

    def _make_item(self, path: str, size: int, files: int, frac: float, label: str | None = None) -> QTreeWidgetItem:
        it = QTreeWidgetItem([label or os.path.basename(path) or path, human_size(size), f"{frac * 100:.1f}%",
                              f"{files:,}".replace(",", ".")])
        it.setData(0, PATH_ROLE, path)
        it.setData(2, FRAC_ROLE, frac)
        it.setToolTip(0, path)
        for c in (1, 2, 3):
            it.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        f = theme.mono_font(9)
        for c in (1, 2, 3):
            it.setFont(c, f)
        it.setData(1, Qt.ItemDataRole.UserRole, size)
        return it

    def _add_placeholder_if_children(self, item: QTreeWidgetItem) -> None:
        if self.tree_model and self.tree_model.children(item.data(0, PATH_ROLE)):
            ph = QTreeWidgetItem(["…"])
            ph.setData(0, Qt.ItemDataRole.UserRole + 2, True)
            item.addChild(ph)

    def _expand(self, item: QTreeWidgetItem) -> None:
        if item.childCount() == 1 and item.child(0).data(0, Qt.ItemDataRole.UserRole + 2):
            item.takeChild(0)
            parent_path = item.data(0, PATH_ROLE)
            parent_size = item.data(1, Qt.ItemDataRole.UserRole) or 1
            for k in self.tree_model.children(parent_path):
                child = self._make_item(k.path, k.size, k.files, k.size / parent_size if parent_size else 0)
                item.addChild(child)
                self._add_placeholder_if_children(child)

    def _reveal_in_tree(self, path: str) -> None:
        if not self.result:
            return
        root_item = self.tree.topLevelItem(0)
        if root_item is None:
            return
        self.tabs.set_index(0)
        self.pages.setCurrentIndex(0)
        cur = root_item
        # kökten hedefe doğru saklı atalar üzerinden in
        chain = [p for p in self._ancestors(path) if p in self.tree_model.nodes]
        for p in chain:
            self._expand(cur)
            found = None
            for i in range(cur.childCount()):
                if cur.child(i).data(0, PATH_ROLE) == p:
                    found = cur.child(i)
                    break
            if found is None:
                break
            cur = found
            cur.setExpanded(True)
        self.tree.setCurrentItem(cur)
        self.tree.scrollToItem(cur)

    def _ancestors(self, path: str) -> list[str]:
        out, p = [], path
        root = self.result.root
        while p and p != root:
            out.append(p)
            nxt = os.path.dirname(p)
            if nxt == p:
                break
            p = nxt
        return list(reversed(out))

    def _tree_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if not item:
            return
        path = item.data(0, PATH_ROLE)
        m = QMenu(self)
        a = m.addAction("Konumu Windows Gezgini'nde aç")
        if m.exec(self.tree.viewport().mapToGlobal(pos)) is a:
            reveal(self, path)
