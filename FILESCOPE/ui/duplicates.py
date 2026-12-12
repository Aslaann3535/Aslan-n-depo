"""Yinelenen dosyalar: boyut ön filtresi + SHA-256; kullanıcı onayı olmadan hiçbir şey silinmez."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QHeaderView, QHBoxLayout, QMenu, QMessageBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import fileops
from core.duplicate_finder import DuplicateGroup, DuplicateResult
from core.formatting import human_duration, human_size, human_time

from . import theme
from .context import AppContext
from .i18n import t
from .widgets import icons
from .widgets.common import Panel, ProgressStrip, SourcePicker, button, make_label, page_header
from .widgets.dialogs import PropertiesDialog
from .widgets.tables import open_file, reveal

PATH_ROLE = Qt.ItemDataRole.UserRole
MAX_GROUPS_SHOWN = 3000


class DuplicatesPage(QWidget):
    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Page")
        self.result: DuplicateResult | None = None
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(16)
        head, _ = page_header(t("Yinelenen Dosyalar"),
                              "Önce boyuta, sonra SHA-256 ile içeriğe göre eşleştirir. Hiçbir dosya otomatik silinmez.")
        root.addWidget(head)

        src = Panel(margins=(16, 12, 16, 12))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(make_label("Kaynak", "muted"))
        self.source = SourcePicker()
        row.addWidget(self.source, 1)
        self.limit_label = make_label("", "faint")
        row.addWidget(self.limit_label)
        self.start_btn = button("Yinelenenleri Bul", "primary", icons.icon("duplicates", "#FFFFFF", 16))
        self.stop_btn = button(t("Durdur"), "", icons.icon("stop", theme.current()["text"], 16))
        self.stop_btn.setEnabled(False)
        row.addWidget(self.start_btn)
        row.addWidget(self.stop_btn)
        src.body.addLayout(row)
        self.progress = ProgressStrip()
        src.body.addWidget(self.progress)
        root.addWidget(src)

        self.summary = Panel(margins=(18, 12, 18, 12))
        srow = QHBoxLayout()
        srow.setSpacing(36)
        self.sum: dict[str, object] = {}
        for key in ("Grup", "Kopya dosya", "Boşa giden alan", "Taranan dosya", "Süre", "Durum"):
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(make_label(key.upper(), "eyebrow"))
            v = make_label("—", "mono")
            f = theme.mono_font(12)
            f.setBold(True)
            v.setFont(f)
            col.addWidget(v)
            srow.addLayout(col)
            self.sum[key] = v
        srow.addStretch(1)
        self.summary.body.addLayout(srow)
        root.addWidget(self.summary)

        panel = Panel(margins=(8, 8, 8, 12))
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Dosya / yol", "Boyut", "Değiştirilme"])
        self.tree.setUniformRowHeights(True)
        self.tree.setIndentation(20)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.setColumnWidth(1, 110)
        self.tree.setColumnWidth(2, 150)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._menu)
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        self.tree.itemChanged.connect(lambda *_: self._update_buttons())
        panel.body.addWidget(self.tree, 1)
        bar = QHBoxLayout()
        bar.setContentsMargins(10, 4, 10, 0)
        bar.setSpacing(8)
        self.reveal_btn = button(t("Konumu Aç"), "", icons.icon("open", theme.current()["text"], 16))
        self.open_btn = button("Dosyayı Aç", "")
        self.props_btn = button(t("Özellikler"), "", icons.icon("info", theme.current()["text"], 16))
        self.keep_btn = button("En eskiyi koru, kalanları işaretle", "", tooltip="Her grupta en eski dosya korunur; "
                               "diğerleri YALNIZCA işaretlenir (silinmez).")
        self.clear_btn = button("İşaretleri temizle", "ghost")
        self.del_btn = button("İşaretlenenleri geri dönüşüm kutusuna taşı", "danger", icons.icon("trash", theme.current()["danger"], 16))
        for b in (self.reveal_btn, self.open_btn, self.props_btn):
            bar.addWidget(b)
        bar.addStretch(1)
        for b in (self.keep_btn, self.clear_btn, self.del_btn):
            bar.addWidget(b)
        panel.body.addLayout(bar)
        root.addWidget(panel, 1)

        self.start_btn.clicked.connect(self.start)
        self.stop_btn.clicked.connect(self.stop)
        self.reveal_btn.clicked.connect(lambda: self._with_selected(lambda p: reveal(self, p)))
        self.open_btn.clicked.connect(lambda: self._with_selected(lambda p: open_file(self, p)))
        self.props_btn.clicked.connect(lambda: self._with_selected(lambda p: PropertiesDialog(p, self).exec()))
        self.keep_btn.clicked.connect(self._mark_all_but_oldest)
        self.clear_btn.clicked.connect(self._clear_marks)
        self.del_btn.clicked.connect(self._delete_marked)
        ctx.tasks.started.connect(self._on_started)
        ctx.tasks.progress.connect(self._on_progress)
        ctx.tasks.finished.connect(lambda *_: self._release())
        ctx.duplicates_finished.connect(self._on_finished)
        ctx.tasks.failed.connect(self._on_failed)
        ctx.settings_changed.connect(self._update_buttons)
        self._update_buttons()
        self._update_limit()

    def on_show(self) -> None:
        self._update_limit()
        self._update_buttons()

    def on_theme_changed(self) -> None:
        c = theme.current()
        self.stop_btn.setIcon(icons.icon("stop", c["text"], 16))
        self.reveal_btn.setIcon(icons.icon("open", c["text"], 16))
        self.props_btn.setIcon(icons.icon("info", c["text"], 16))
        self.del_btn.setIcon(icons.icon("trash", c["danger"], 16))

    def _update_limit(self) -> None:
        self.limit_label.setText(f"alt sınır {self.ctx.settings.min_duplicate_size_kb} KB")

    # ------------------------------------------------------------------- görev
    def start(self) -> None:
        path = self.source.path()
        if not path or not os.path.isdir(path):
            QMessageBox.warning(self, "Kaynak yok", "Geçerli bir disk veya klasör seçin.")
            return
        if not self.ctx.start_duplicates([path]):
            QMessageBox.information(self, "Meşgul", "Başka bir işlem çalışıyor. Bitmesini bekleyin veya durdurun.")

    def stop(self) -> None:
        self.ctx.tasks.cancel()
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText("Durduruluyor…")

    def _on_started(self, kind: str, label: str) -> None:
        self.start_btn.setEnabled(False)
        self.source.setEnabled(False)
        if kind == "dup":
            self.stop_btn.setEnabled(True)
            self.stop_btn.setText(t("Durdur"))
            self.progress.start("Başlatılıyor…")
            self.tree.clear()

    def _on_progress(self, kind: str, p) -> None:
        if kind == "dup":
            self.progress.update_dup(p)

    def _release(self) -> None:
        self.start_btn.setEnabled(True)
        self.source.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText(t("Durdur"))
        self.progress.stop()

    def _on_failed(self, kind: str, msg: str) -> None:
        self._release()
        if kind == "dup":
            QMessageBox.critical(self, "Arama başarısız", msg)

    def _on_finished(self, res: DuplicateResult) -> None:
        self.result = res
        self._populate(res)

    # ---------------------------------------------------------------- sonuç
    def _populate(self, res: DuplicateResult) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        for g in res.groups[:MAX_GROUPS_SHOWN]:
            top = QTreeWidgetItem([f"{len(g.paths)} kopya  ·  {g.digest[:12]}…", human_size(g.size),
                                   f"{human_size(g.wasted)} boşa"])
            top.setFlags(Qt.ItemFlag.ItemIsEnabled)
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            top.setData(0, Qt.ItemDataRole.UserRole + 1, g.size)
            self.tree.addTopLevelItem(top)
            for p in g.paths:
                try:
                    mt = human_time(os.stat(p).st_mtime)
                except OSError:
                    mt = "—"
                ch = QTreeWidgetItem([p, human_size(g.size), mt])
                ch.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
                ch.setCheckState(0, Qt.CheckState.Unchecked)
                ch.setData(0, PATH_ROLE, p)
                ch.setToolTip(0, p)
                top.addChild(ch)
            top.setExpanded(len(res.groups) <= 60)
        self.tree.blockSignals(False)
        S = self.sum
        S["Grup"].setText(str(len(res.groups)))
        S["Kopya dosya"].setText(str(sum(len(g.paths) for g in res.groups)))
        S["Boşa giden alan"].setText(human_size(res.wasted_total))
        S["Taranan dosya"].setText(f"{res.files_scanned:,}".replace(",", "."))
        S["Süre"].setText(human_duration(res.duration))
        note = ""
        if len(res.groups) > MAX_GROUPS_SHOWN:
            note = f" · ilk {MAX_GROUPS_SHOWN} grup gösteriliyor"
        err = f" · {res.error_count} erişilemeyen" if res.error_count else ""
        S["Durum"].setText(("İptal edildi (kısmi)" if not res.completed else "Tamamlandı") + err + note)
        self._update_buttons()

    # ------------------------------------------------------------- seçim/işlem
    def _selected_path(self) -> str | None:
        it = self.tree.currentItem()
        return it.data(0, PATH_ROLE) if it is not None else None

    def _with_selected(self, fn) -> None:
        p = self._selected_path()
        if p:
            fn(p)

    def _children(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            yield top, [top.child(j) for j in range(top.childCount())]

    def _marked(self) -> list[QTreeWidgetItem]:
        return [c for _, kids in self._children() for c in kids if c.checkState(0) == Qt.CheckState.Checked]

    def _mark_all_but_oldest(self) -> None:
        self.tree.blockSignals(True)
        for _, kids in self._children():
            def mt(c):
                try:
                    return os.stat(c.data(0, PATH_ROLE)).st_mtime
                except OSError:
                    return float("inf")
            keep = min(kids, key=mt)
            for c in kids:
                c.setCheckState(0, Qt.CheckState.Unchecked if c is keep else Qt.CheckState.Checked)
        self.tree.blockSignals(False)
        self._update_buttons()

    def _clear_marks(self) -> None:
        self.tree.blockSignals(True)
        for _, kids in self._children():
            for c in kids:
                c.setCheckState(0, Qt.CheckState.Unchecked)
        self.tree.blockSignals(False)
        self._update_buttons()

    def _update_buttons(self) -> None:
        has_sel = self._selected_path() is not None
        for b in (self.reveal_btn, self.open_btn, self.props_btn):
            b.setEnabled(has_sel)
        has_groups = self.tree.topLevelItemCount() > 0
        self.keep_btn.setEnabled(has_groups)
        self.clear_btn.setEnabled(has_groups)
        allow = self.ctx.settings.allow_delete
        n = len(self._marked())
        self.del_btn.setEnabled(allow and n > 0)
        self.del_btn.setToolTip("" if allow else "Silme özelliği kapalı. Ayarlar → Güvenlik bölümünden etkinleştirilebilir.")

    def _menu(self, pos) -> None:
        p = self._selected_path()
        if not p:
            return
        m = QMenu(self)
        a1 = m.addAction("Konumu Windows Gezgini'nde aç")
        a2 = m.addAction("Dosyayı aç")
        a3 = m.addAction("Özellikler")
        a4 = m.addAction("Yolu kopyala")
        act = m.exec(self.tree.viewport().mapToGlobal(pos))
        if act is a1:
            reveal(self, p)
        elif act is a2:
            open_file(self, p)
        elif act is a3:
            PropertiesDialog(p, self).exec()
        elif act is a4:
            QGuiApplication.clipboard().setText(p)

    def _delete_marked(self) -> None:
        if not self.ctx.settings.allow_delete:
            return
        marked = self._marked()
        if not marked:
            return
        # Her grupta en az bir kopya KALMALI
        for top, kids in self._children():
            if kids and all(k.checkState(0) == Qt.CheckState.Checked for k in kids):
                QMessageBox.warning(self, "Güvenlik denetimi",
                                    "Bir gruptaki TÜM kopyalar işaretli. Her grupta en az bir dosya korunmalıdır.")
                return
        paths = [m.data(0, PATH_ROLE) for m in marked]
        total = sum(self._size_of(m) for m in marked)
        if not self._confirm_delete(paths, total):
            return
        done: list[str] = []
        errors: list[str] = []
        for p in paths:          # her dosya ayrı: biri başarısız olsa diğerleri etkilenmez
            try:
                done += fileops.move_to_recycle_bin([p], self.ctx.settings.allow_delete)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{p}: {exc}")
        if errors:
            QMessageBox.critical(self, "Bazı dosyalar taşınamadı", "\n".join(errors[:15]))
        for it in marked:
            if it.data(0, PATH_ROLE) in done:
                parent = it.parent()
                parent.removeChild(it)
                if parent.childCount() < 2:
                    self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(parent))
        self._update_buttons()

    def _confirm_delete(self, paths: list[str], total: int) -> bool:
        """Kullanıcıdan açık onay ister (varsayılan düğme: Vazgeç)."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Silme onayı")
        box.setText(f"{len(paths)} dosya ({human_size(total)}) Geri Dönüşüm Kutusu'na taşınacak.")
        box.setInformativeText("Dosyalar kalıcı olarak silinmez; Geri Dönüşüm Kutusu'ndan geri yüklenebilir.")
        box.setDetailedText("\n".join(paths))
        yes = box.addButton("Geri Dönüşüm Kutusu'na taşı", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton("Vazgeç", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        return box.clickedButton() is yes

    @staticmethod
    def _size_of(item: QTreeWidgetItem) -> int:
        try:
            return os.path.getsize(item.data(0, PATH_ROLE))
        except OSError:
            return 0
