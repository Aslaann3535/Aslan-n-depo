"""Uygulama içi dosya gezgini: klasör ağacı, dosya listesi, özellikler, türe göre filtre."""
from __future__ import annotations

import logging
import os
import stat as stat_mod
import threading

from PySide6.QtCore import (QAbstractTableModel, QDir, QModelIndex, QSortFilterProxyModel, Qt, QThread, Signal)
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileSystemModel, QHBoxLayout, QHeaderView, QLineEdit,
                               QMenu, QMessageBox, QSplitter, QTableView, QTreeView, QVBoxLayout, QWidget)

from core import fileops
from core.file_scanner import ALL_CATEGORIES, ScanOptions, categorize, scan
from core.formatting import human_size, human_time

from . import theme
from .context import AppContext
from .i18n import t
from .widgets import icons
from .widgets.common import Panel, button, make_label, page_header
from .widgets.dialogs import PropertiesDialog
from .widgets.tables import open_file, reveal

log = logging.getLogger(__name__)
MAX_ENTRIES = 50_000
SORT_ROLE = Qt.ItemDataRole.UserRole + 1
IS_DIR_ROLE = Qt.ItemDataRole.UserRole + 2
PATH_ROLE = Qt.ItemDataRole.UserRole
COLS = ["Ad", "Tür", "Boyut", "Değiştirilme"]


class Entry:
    __slots__ = ("name", "path", "is_dir", "size", "mtime", "category")

    def __init__(self, name, path, is_dir, size, mtime):
        self.name, self.path, self.is_dir, self.size, self.mtime = name, path, is_dir, size, mtime
        self.category = "Klasör" if is_dir else categorize(name)


def list_directory(path: str) -> tuple[list[Entry], str | None]:
    """Klasör içeriğini okur. Hata olursa (liste, hata iletisi) döner; sembolik bağlantılar izlenmez."""
    out: list[Entry] = []
    try:
        with os.scandir(path) as it:
            for e in it:
                if len(out) >= MAX_ENTRIES:
                    return out, f"Çok fazla öğe; ilk {MAX_ENTRIES} gösteriliyor."
                try:
                    st = e.stat(follow_symlinks=False)
                    is_dir = stat_mod.S_ISDIR(st.st_mode)
                    out.append(Entry(e.name, e.path, is_dir, 0 if is_dir else st.st_size, st.st_mtime))
                except OSError:
                    out.append(Entry(e.name, e.path, False, 0, 0.0))
    except OSError as exc:
        log.warning("Klasör okunamadı %s: %s", path, exc)
        return [], f"Erişilemedi: {exc}"
    return out, None


class DirModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.entries: list[Entry] = []

    def set_entries(self, entries: list[Entry]) -> None:
        self.beginResetModel()
        self.entries = entries
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.entries)

    def columnCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(COLS)

    def headerData(self, s, o, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if o == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return COLS[s]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        e = self.entries[index.row()]
        c = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return [e.name, e.category, "" if e.is_dir else human_size(e.size), human_time(e.mtime)][c]
        if role == SORT_ROLE:
            return [e.name.lower(), e.category, e.size, e.mtime][c]
        if role == IS_DIR_ROLE:
            return e.is_dir
        if role == PATH_ROLE:
            return e.path
        if role == Qt.ItemDataRole.TextAlignmentRole and c == 2:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.FontRole and c in (2, 3):
            return theme.mono_font(9)
        if role == Qt.ItemDataRole.ForegroundRole and c in (1, 3):
            return theme.color("muted")
        if role == Qt.ItemDataRole.DecorationRole and c == 0:
            return icons.icon("folder" if e.is_dir else "large",
                              theme.current()["accent"] if e.is_dir else theme.current()["faint"], 16)
        return None


class DirProxy(QSortFilterProxyModel):
    """Klasörler her zaman üstte; türe ve ada göre süzme."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.category = ""
        self.needle = ""
        self.setSortRole(SORT_ROLE)
        self.setDynamicSortFilter(False)

    def set_filter(self, category: str, needle: str) -> None:
        self.category, self.needle = category, needle.lower()
        self.invalidate()

    def filterAcceptsRow(self, row, parent):  # noqa: N802
        e = self.sourceModel().entries[row]
        if self.needle and self.needle not in e.name.lower():
            return False
        if self.category and not e.is_dir and e.category != self.category:
            return False
        return True

    def lessThan(self, left, right):  # noqa: N802
        ld = self.sourceModel().data(left, IS_DIR_ROLE)
        rd = self.sourceModel().data(right, IS_DIR_ROLE)
        if ld != rd:
            return ld if self.sortOrder() == Qt.SortOrder.AscendingOrder else not ld
        return super().lessThan(left, right)


class _SizeJob(QThread):
    done = Signal(str, object)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path
        self.cancel = threading.Event()

    def run(self) -> None:
        try:
            res = scan(self.path, ScanOptions(top_files_limit=1), self.cancel)
            self.done.emit(self.path, res)
        except Exception as exc:  # noqa: BLE001
            log.exception("Klasör boyutu hesaplanamadı")
            self.done.emit(self.path, exc)


class ExplorerPage(QWidget):
    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Page")
        self.current = ""
        self._history: list[str] = []
        self._size_job: _SizeJob | None = None
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(14)
        head, _ = page_header(t("Dosya Gezgini"), "Klasörlere göz atın, özellikleri görün, konumu Windows Gezgini'nde açın.")
        root.addWidget(head)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        c = theme.current()
        self.back_btn = button("", "ghost", icons.icon("back", c["muted"], 18), "Geri")
        self.up_btn = button("", "ghost", icons.icon("up", c["muted"], 18), "Üst klasör")
        self.refresh_btn = button("", "ghost", icons.icon("refresh", c["muted"], 18), "Yenile")
        self.address = QLineEdit()
        self.address.setPlaceholderText("Klasör yolu…")
        self.cat = QComboBox()
        self.cat.addItems([t("Tümü"), *ALL_CATEGORIES])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Bu klasörde ara…")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(240)
        for w in (self.back_btn, self.up_btn, self.refresh_btn):
            bar.addWidget(w)
        bar.addWidget(self.address, 1)
        bar.addWidget(self.cat)
        bar.addWidget(self.search)
        root.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = Panel(margins=(6, 8, 6, 8))
        self.fs = QFileSystemModel(self)
        self.fs.setFilter(QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot | QDir.Filter.Drives)
        self.fs.setRootPath("")
        self.tree = QTreeView()
        self.tree.setModel(self.fs)
        self.tree.setRootIndex(self.fs.index(""))
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setHeaderHidden(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setAnimated(True)
        left.body.addWidget(self.tree)
        left.setMinimumWidth(220)
        split.addWidget(left)

        mid = Panel(margins=(6, 8, 6, 8))
        self.model = DirModel(self)
        self.proxy = DirProxy(self)
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 100)
        self.table.setColumnWidth(2, 100)
        self.table.setColumnWidth(3, 140)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.msg = make_label("", "muted")
        mid.body.addWidget(self.table, 1)
        mid.body.addWidget(self.msg)
        split.addWidget(mid)

        right = Panel("Özellikler", margins=(16, 14, 16, 14))
        right.setMinimumWidth(270)
        right.setMaximumWidth(340)
        self.props = QVBoxLayout()
        self.props.setSpacing(6)
        self.prop_name = make_label("Bir öğe seçin", "h2", wrap=True)
        self.prop_body = make_label("", "mono", wrap=True)
        self.prop_body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        right.body.addWidget(self.prop_name)
        right.body.addWidget(self.prop_body)
        self.size_btn = button("Klasör boyutunu hesapla", "")
        self.reveal_btn = button(t("Konumu Aç"), "", icons.icon("open", c["text"], 16))
        self.open_btn = button("Aç", "")
        self.full_btn = button(t("Özellikler"), "", icons.icon("info", c["text"], 16))
        for b in (self.size_btn, self.reveal_btn, self.open_btn, self.full_btn):
            right.body.addWidget(b)
        right.body.addStretch(1)
        split.addWidget(right)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 5)
        split.setStretchFactor(2, 2)
        root.addWidget(split, 1)

        self.tree.clicked.connect(lambda i: self.navigate(self.fs.filePath(i)))
        self.table.doubleClicked.connect(self._activate)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._show_props())
        self.table.customContextMenuRequested.connect(self._menu)
        self.address.returnPressed.connect(lambda: self.navigate(self.address.text().strip().strip('"')))
        self.back_btn.clicked.connect(self._back)
        self.up_btn.clicked.connect(self._up)
        self.refresh_btn.clicked.connect(lambda: self.navigate(self.current, push=False))
        self.cat.currentIndexChanged.connect(self._filter)
        self.search.textChanged.connect(self._filter)
        self.size_btn.clicked.connect(self._calc_size)
        self.reveal_btn.clicked.connect(lambda: self._sel_do(lambda p: reveal(self, p)))
        self.open_btn.clicked.connect(lambda: self._sel_do(lambda p: open_file(self, p)))
        self.full_btn.clicked.connect(lambda: self._sel_do(lambda p: PropertiesDialog(p, self).exec()))
        self.proxy.sort(0, Qt.SortOrder.AscendingOrder)
        self.table.horizontalHeader().setSortIndicator(0, Qt.SortOrder.AscendingOrder)

        start = ctx.settings.default_scan_folder
        self.navigate(start if os.path.isdir(start) else os.path.expanduser("~"))
        self._show_props()

    def on_theme_changed(self) -> None:
        c = theme.current()
        self.back_btn.setIcon(icons.icon("back", c["muted"], 18))
        self.up_btn.setIcon(icons.icon("up", c["muted"], 18))
        self.refresh_btn.setIcon(icons.icon("refresh", c["muted"], 18))
        self.reveal_btn.setIcon(icons.icon("open", c["text"], 16))
        self.full_btn.setIcon(icons.icon("info", c["text"], 16))
        self.model.layoutChanged.emit()

    # --------------------------------------------------------------- gezinme
    def navigate(self, path: str, push: bool = True) -> None:
        path = os.path.abspath(path) if path else ""
        if not path or not os.path.isdir(path):
            QMessageBox.warning(self, "Klasör bulunamadı", f"Geçerli bir klasör değil:\n{path}")
            self.address.setText(self.current)
            return
        if self._size_job:
            self._size_job.cancel.set()
        if push and self.current and self.current != path:
            self._history.append(self.current)
        self.current = path
        self.address.setText(path)
        entries, err = list_directory(path)
        self.model.set_entries(entries)
        self.proxy.invalidate()
        self.proxy.sort(self.table.horizontalHeader().sortIndicatorSection(),
                        self.table.horizontalHeader().sortIndicatorOrder())
        self._filter()
        n_dir = sum(1 for e in entries if e.is_dir)
        total = sum(e.size for e in entries if not e.is_dir)
        self.msg.setText(err or f"{n_dir} klasör · {len(entries) - n_dir} dosya · {human_size(total)} (yalnızca bu klasördeki dosyalar)")
        idx = self.fs.index(path)
        if idx.isValid():
            self.tree.setCurrentIndex(idx)
            self.tree.scrollTo(idx)
        self.back_btn.setEnabled(bool(self._history))
        self.up_btn.setEnabled(os.path.dirname(path) != path)
        self._show_props()

    def _back(self) -> None:
        if self._history:
            self.navigate(self._history.pop(), push=False)

    def _up(self) -> None:
        parent = os.path.dirname(self.current)
        if parent and parent != self.current:
            self.navigate(parent)

    def _filter(self) -> None:
        cat = self.cat.currentText()
        self.proxy.set_filter("" if cat == t("Tümü") else cat, self.search.text())

    def _selected(self) -> Entry | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.model.entries[self.proxy.mapToSource(rows[0]).row()]

    def _sel_do(self, fn) -> None:
        e = self._selected()
        fn(e.path if e else self.current)

    def _activate(self, idx) -> None:
        e = self.model.entries[self.proxy.mapToSource(idx).row()]
        if e.is_dir:
            self.navigate(e.path)
        else:
            open_file(self, e.path)

    # ------------------------------------------------------------- özellikler
    def _show_props(self) -> None:
        e = self._selected()
        path = e.path if e else self.current
        self.size_btn.setVisible(bool(e is None or e.is_dir))
        self.open_btn.setEnabled(e is not None)
        if not path:
            return
        try:
            p = fileops.file_properties(path)
        except OSError as exc:
            self.prop_name.setText(os.path.basename(path) or path)
            self.prop_body.setText(f"Okunamadı: {exc}")
            return
        self.prop_name.setText(p.name or p.path)
        lines = [f"Tür        {p.category}"]
        if not p.is_dir:
            lines.append(f"Boyut      {human_size(p.size)}")
        lines += [f"Değişti    {human_time(p.modified)}", f"Oluştu     {human_time(p.created)}",
                  f"Erişim     {human_time(p.accessed)}"]
        flags = [n for n, on in (("gizli", p.hidden), ("salt okunur", p.readonly), ("korunan", p.protected)) if on]
        if flags:
            lines.append("Öznitelik  " + ", ".join(flags))
        lines.append("")
        lines.append(p.path)
        self.prop_body.setText("\n".join(lines))

    def _calc_size(self) -> None:
        e = self._selected()
        path = e.path if e else self.current
        if self._size_job:
            self._size_job.cancel.set()
        self.prop_body.setText(self.prop_body.text() + "\n\nBoyut hesaplanıyor…")
        job = _SizeJob(path, self)
        job.done.connect(self._size_done)
        job.finished.connect(job.deleteLater)
        self._size_job = job
        job.start()

    def _size_done(self, path: str, res) -> None:
        sel = self._selected()
        cur = sel.path if sel else self.current
        if path != cur:
            return
        if isinstance(res, Exception):
            self.prop_body.setText(self.prop_body.text() + f"\nHata: {res}")
            return
        self._show_props()
        extra = f"\n\nKlasör boyutu  {human_size(res.total_size)}\nDosya          {res.file_count}"
        if res.error_count:
            extra += f"\nErişilemeyen   {res.error_count}"
        self.prop_body.setText(self.prop_body.text() + extra)

    def _menu(self, pos) -> None:
        e = self._selected()
        if not e:
            return
        m = QMenu(self)
        a1 = m.addAction("Konumu Windows Gezgini'nde aç")
        a2 = m.addAction("Aç")
        a3 = m.addAction("Özellikler")
        a4 = m.addAction("Yolu kopyala")
        act = m.exec(self.table.viewport().mapToGlobal(pos))
        if act is a1:
            reveal(self, e.path)
        elif act is a2:
            (self.navigate if e.is_dir else (lambda p: open_file(self, p)))(e.path)
        elif act is a3:
            PropertiesDialog(e.path, self).exec()
        elif act is a4:
            QGuiApplication.clipboard().setText(e.path)

    def shutdown(self) -> None:
        if self._size_job:
            self._size_job.cancel.set()
            self._size_job.wait(3000)
