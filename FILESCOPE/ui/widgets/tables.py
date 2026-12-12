"""Dosya tablosu modeli ve bağlam menüsü."""
from __future__ import annotations

import os

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QMenu, QMessageBox, QTableView

from core import fileops
from core.file_scanner import FileEntry
from core.formatting import human_size, human_time

from .. import theme
from .dialogs import PropertiesDialog

SORT_ROLE = Qt.ItemDataRole.UserRole + 1
COLUMNS = ["Ad", "Boyut", "Konum", "Değiştirilme"]


class FileTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.files: list[FileEntry] = []

    def set_files(self, files: list[FileEntry]) -> None:
        self.beginResetModel()
        self.files = list(files)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.files)

    def columnCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return COLUMNS[section]
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.TextAlignmentRole and section == 1:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        f = self.files[index.row()]
        c = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if c == 0:
                return os.path.basename(f.path)
            if c == 1:
                return human_size(f.size)
            if c == 2:
                return os.path.dirname(f.path)
            return human_time(f.mtime)
        if role == SORT_ROLE:
            return [os.path.basename(f.path).lower(), f.size, os.path.dirname(f.path).lower(), f.mtime][c]
        if role == Qt.ItemDataRole.ToolTipRole:
            return f.path
        if role == Qt.ItemDataRole.TextAlignmentRole and c == 1:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.FontRole and c in (1, 3):
            return theme.mono_font(9)
        if role == Qt.ItemDataRole.ForegroundRole and c in (2, 3):
            return theme.color("muted")
        if role == Qt.ItemDataRole.UserRole:
            return f.path
        return None


class FileTable(QTableView):
    """Sıralanabilir dosya tablosu; bağlam menüsü: konumu aç, aç, özellikler, yolu kopyala."""

    revealed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.model_ = FileTableModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model_)
        self.proxy.setSortRole(SORT_ROLE)
        self.setModel(self.proxy)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(34)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        h = self.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        h.setStretchLastSection(False)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.setColumnWidth(0, 260)
        self.setColumnWidth(1, 100)
        self.setColumnWidth(3, 140)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.doubleClicked.connect(lambda _i: self.reveal_selected())
        self.sortByColumn(1, Qt.SortOrder.DescendingOrder)

    def set_files(self, files: list[FileEntry]) -> None:
        self.model_.set_files(files)

    def selected_paths(self) -> list[str]:
        rows = {self.proxy.mapToSource(i).row() for i in self.selectionModel().selectedRows()}
        return [self.model_.files[r].path for r in sorted(rows)]

    def reveal_selected(self) -> None:
        paths = self.selected_paths()
        if paths:
            reveal(self, paths[0])
            self.revealed.emit(paths[0])

    def _menu(self, pos) -> None:
        paths = self.selected_paths()
        if not paths:
            return
        m = QMenu(self)
        a1 = m.addAction("Konumu Windows Gezgini'nde aç")
        a2 = m.addAction("Dosyayı aç")
        a3 = m.addAction("Özellikler")
        m.addSeparator()
        a4 = m.addAction("Yolu kopyala")
        act = m.exec(self.viewport().mapToGlobal(pos))
        if act is a1:
            reveal(self, paths[0])
        elif act is a2:
            open_file(self, paths[0])
        elif act is a3:
            PropertiesDialog(paths[0], self).exec()
        elif act is a4:
            QGuiApplication.clipboard().setText("\n".join(paths))


def reveal(parent, path: str) -> None:
    try:
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        fileops.reveal_in_explorer(path)
    except Exception as exc:  # noqa: BLE001
        QMessageBox.warning(parent, "Konum açılamadı", f"{path}\n\n{exc}")


def open_file(parent, path: str) -> None:
    try:
        fileops.open_path(path)
    except Exception as exc:  # noqa: BLE001
        QMessageBox.warning(parent, "Dosya açılamadı", f"{path}\n\n{exc}")
