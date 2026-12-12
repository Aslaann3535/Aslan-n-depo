"""Startup Manager: başlangıç uygulamalarını listeler; değişiklik yalnızca onayla yapılır."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QWidget)

from core.startup_manager import StartupEntry, StartupManager
from core.util import IS_WINDOWS, is_admin
from core.workers import TaskRunner
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card


class StartupPage(BasePage):
    def __init__(self, runner: TaskRunner) -> None:
        super().__init__("Startup Manager",
                         "Windows açılışında başlayan uygulamalar. Kayıt silinmez; yalnızca Görev Yöneticisi ile aynı "
                         "“onay” bayrağı değişir (geri alınabilir). Tüm kullanıcıları etkileyen girdiler yönetici izni ister.")
        self.runner = runner
        self.mgr = StartupManager()
        self.entries: list[StartupEntry] = []
        bar = QHBoxLayout()
        self.btn_refresh = QPushButton("Yenile")
        self.btn_enable = QPushButton("Etkinleştir…")
        self.btn_disable = QPushButton("Devre dışı bırak…"); self.btn_disable.setObjectName("danger")
        self.status = QLabel(""); self.status.setObjectName("muted")
        for b in (self.btn_enable, self.btn_disable):
            b.setEnabled(False)
        bar.addWidget(self.btn_refresh); bar.addWidget(self.btn_enable); bar.addWidget(self.btn_disable)
        bar.addStretch(1); bar.addWidget(self.status)
        self.add_layout(bar)
        self.admin_note = QLabel("")
        self.admin_note.setObjectName("warn"); self.admin_note.setWordWrap(True)
        self.body.addWidget(self.admin_note)
        card = Card(shadow=False)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Ad", "Durum", "Konum", "Yönetici izni", "Komut"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(380)
        h = self.table.horizontalHeader(); h.setSectionResizeMode(QHeaderView.ResizeToContents)
        h.setStretchLastSection(True)
        card.lay.addWidget(self.table)
        self.body.addWidget(card, 1)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_enable.clicked.connect(lambda: self.change(True))
        self.btn_disable.clicked.connect(lambda: self.change(False))
        self.table.itemSelectionChanged.connect(self._sel)
        if not IS_WINDOWS:
            self.admin_note.setText("Bu özellik yalnızca Windows'ta çalışır; bu sistemde başlangıç girdisi listelenmez.")
        elif not is_admin():
            self.admin_note.setText("Standart kullanıcı olarak çalışıyorsunuz: “Yönetici izni = evet” olan girdiler "
                                    "listelenir ama değiştirilemez. Değiştirmek için PULSE'u yönetici olarak başlatın.")
        self._loaded = False

    def on_activated(self, active: bool) -> None:
        if active and not self._loaded:
            self.refresh()

    def refresh(self) -> None:
        self.status.setText("Okunuyor…")
        self.runner.submit(self.mgr.list_entries, callback=self._loaded_cb,
                           errback=lambda e: self.status.setText(f"Okuma hatası: {e}"))

    def _loaded_cb(self, entries: list[StartupEntry]) -> None:
        self._loaded = True
        self.entries = entries
        self.table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            vals = [e.name, "Etkin" if e.enabled else "Devre dışı", e.location,
                    "evet" if e.needs_admin else "hayır", e.command]
            for c, t in enumerate(vals):
                it = QTableWidgetItem(t)
                if c == 1:
                    it.setForeground(QColor(theme.OK if e.enabled else theme.MUTED))
                self.table.setItem(r, c, it)
        self.status.setText(f"{len(entries)} girdi")
        self._sel()

    def _selected(self) -> Optional[StartupEntry]:
        rows = self.table.selectionModel().selectedRows()
        return self.entries[rows[0].row()] if rows else None

    def _sel(self) -> None:
        e = self._selected()
        self.btn_enable.setEnabled(bool(e) and not e.enabled)
        self.btn_disable.setEnabled(bool(e) and e.enabled)

    def change(self, enable: bool) -> None:
        e = self._selected()
        if not e:
            return
        verb = "etkinleştirilsin" if enable else "devre dışı bırakılsın"
        extra = ("\n\n⚠ Bu girdi tüm kullanıcıları etkiler ve yönetici izni gerektirir."
                 if e.needs_admin else "")
        a = QMessageBox.question(self, "Başlangıç değişikliğini onayla",
                                 f"“{e.name}” başlangıçta {verb} mı?\n\nKonum: {e.location}\nKomut: {e.command}{extra}",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if a != QMessageBox.Yes:
            return
        self.status.setText("Uygulanıyor…")
        self.runner.submit(self.mgr.set_enabled, e, enable, callback=self._changed,
                           errback=lambda ex: self.status.setText(f"Hata: {ex}"))

    def _changed(self, res: tuple[bool, str]) -> None:
        ok, msg = res
        self.status.setText(msg)
        if not ok:
            QMessageBox.warning(self, "Değişiklik yapılamadı", msg)
        self.refresh()
