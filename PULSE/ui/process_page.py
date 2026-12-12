"""Process Manager: sıralama, arama ve YALNIZCA kullanıcı onayıyla işlem sonlandırma."""
from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTableView, QWidget)

from core.process_manager import ProcessManager
from core.util import fmt_bytes, is_admin
from core.workers import TaskRunner
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card

COLS = ["İşlem", "PID", "CPU %", "RAM", "İş parçacığı", "Kullanıcı", "Durum"]


class ProcessModel(QAbstractTableModel):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[str, Any]] = []

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(COLS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return COLS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        r = self.rows[index.row()]
        c = index.column()
        if role == Qt.DisplayRole:
            return (r["name"], r["pid"], f"{r['cpu']:.1f}", fmt_bytes(r["rss"]), r["threads"],
                    r["user"].split("\\")[-1], r["status"])[c]
        if role == Qt.UserRole:  # sıralama anahtarı
            return (r["name"].lower(), r["pid"], r["cpu"], r["rss"], r["threads"], r["user"].lower(), r["status"])[c]
        if role == Qt.TextAlignmentRole and c in (1, 2, 3, 4):
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.ForegroundRole:
            if c == 2 and r["cpu"] >= 50:
                return QColor(theme.BAD)
            if c == 2 and r["cpu"] >= 20:
                return QColor(theme.WARN)
            if r["protected"]:
                return QColor(theme.MUTED)
        if role == Qt.ToolTipRole and r["protected"]:
            return f"Korumalı: {r['protected']} — sonlandırılamaz"
        return None

    def set_rows(self, rows: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class SortProxy(QSortFilterProxyModel):
    def __init__(self) -> None:
        super().__init__()
        self.setSortRole(Qt.UserRole)
        self.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self._needle = ""

    def set_needle(self, t: str) -> None:
        self._needle = t.strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, row: int, parent: QModelIndex) -> bool:
        if not self._needle:
            return True
        r = self.sourceModel().rows[row]
        return self._needle in r["name"].lower() or self._needle in str(r["pid"]) or self._needle in r["user"].lower()


class ProcessPage(BasePage):
    def __init__(self, runner: TaskRunner, on_kill=None) -> None:
        super().__init__("Process Manager", "CPU/RAM'e göre sıralayın, arayın. Sonlandırma yalnızca açık onayınızla "
                                            "çalışır; kritik sistem işlemleri engellenir.", scroll=False)
        self.runner = runner
        self.model = ProcessModel()
        self.proxy = SortProxy(); self.proxy.setSourceModel(self.model)
        bar = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("İşlem adı, PID veya kullanıcı ara…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.proxy.set_needle)
        self.pause = QCheckBox("Listeyi dondur")
        self.btn_kill = QPushButton("İşlemi sonlandır…"); self.btn_kill.setObjectName("danger")
        self.btn_kill.setEnabled(False)
        self.btn_kill.clicked.connect(self.kill_selected)
        self.summary = QLabel(""); self.summary.setObjectName("muted")
        bar.addWidget(self.search, 1); bar.addWidget(self.pause); bar.addWidget(self.btn_kill)
        self.add_layout(bar)
        self.body.addWidget(self.summary)
        card = Card(shadow=False)
        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setSortingEnabled(True)
        self.view.setAlternatingRowColors(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.view.verticalHeader().setVisible(False)
        self.view.verticalHeader().setDefaultSectionSize(28)
        h = self.view.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive); h.setStretchLastSection(True)
        for i, wd in enumerate((260, 70, 80, 100, 100, 160, 90)):
            self.view.setColumnWidth(i, wd)
        self.view.sortByColumn(2, Qt.DescendingOrder)
        self.view.selectionModel().selectionChanged.connect(self._sel_changed)
        card.lay.addWidget(self.view)
        self.body.addWidget(card, 1)
        self._sel_pid: Optional[int] = None
        self._busy = False

    # ------------------------------------------------------------------
    def on_processes(self, rows: list, meta: dict) -> None:
        self.summary.setText(f"{meta['process_count']} işlem · {meta['thread_count']} iş parçacığı"
                             + ("" if is_admin() else " · standart kullanıcı: bazı işlemlere erişim kısıtlı"))
        if self.pause.isChecked() or not self.isVisible():
            return
        self.model.set_rows(rows)
        if self._sel_pid is not None:   # seçimi PID ile geri yükle
            for i, r in enumerate(self.model.rows):
                if r["pid"] == self._sel_pid:
                    idx = self.proxy.mapFromSource(self.model.index(i, 0))
                    if idx.isValid():
                        self.view.selectRow(idx.row())
                    break

    def _selected_row(self) -> Optional[dict]:
        idx = self.view.selectionModel().selectedRows()
        if not idx:
            return None
        return self.model.rows[self.proxy.mapToSource(idx[0]).row()]

    def _sel_changed(self, *_a) -> None:
        r = self._selected_row()
        self._sel_pid = r["pid"] if r else self._sel_pid
        self.btn_kill.setEnabled(bool(r))

    def kill_selected(self) -> None:
        r = self._selected_row()
        if not r or self._busy:
            return
        ok, note = ProcessManager.check_terminate(r["pid"])
        if not ok:
            QMessageBox.warning(self, "Sonlandırma engellendi", f"{r['name']} (PID {r['pid']})\n\n{note}")
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("İşlemi sonlandır")
        box.setText(f"“{r['name']}” (PID {r['pid']}) sonlandırılsın mı?")
        box.setInformativeText("Kaydedilmemiş veriler kaybolabilir." + (f"\n\n⚠ {note}" if note else ""))
        yes = box.addButton("Sonlandır", QMessageBox.DestructiveRole)
        box.addButton("Vazgeç", QMessageBox.RejectRole)
        box.setDefaultButton(box.buttons()[-1])
        box.exec()
        if box.clickedButton() is not yes:
            return
        self._terminate(r, force=False)

    def _terminate(self, r: dict, force: bool) -> None:
        self._busy = True
        self.btn_kill.setEnabled(False)
        self.runner.submit(ProcessManager.terminate, r["pid"], force,
                           callback=lambda res, r=r, force=force: self._killed(r, force, res),
                           errback=lambda e: self._killed(r, force, (False, f"Hata: {e}")))

    def _killed(self, r: dict, force: bool, res: tuple[bool, str]) -> None:
        self._busy = False
        self.btn_kill.setEnabled(self._selected_row() is not None)
        ok, msg = res
        if ok:
            self.summary.setText(msg)
            return
        if not force and "kapanmadı" in msg:
            a = QMessageBox.question(self, "İşlem kapanmadı", f"{msg}\nZorla sonlandırılsın mı?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if a == QMessageBox.Yes:
                self._terminate(r, force=True)
            return
        QMessageBox.warning(self, "Sonlandırılamadı", msg)

    def on_activated(self, active: bool) -> None:
        pass
