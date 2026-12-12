"""System Information."""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from core.system_info import collect_system_info
from core.workers import TaskRunner
from .base_page import BasePage
from .widgets.basic import Card, KeyValueGrid


class SystemPage(BasePage):
    def __init__(self, runner: TaskRunner) -> None:
        super().__init__("System Information",
                         "Windows sürümü, işlemci, anakart, BIOS, RAM ve GPU bilgileri. Erişilemeyen alanlar "
                         "“Erişilemedi” olarak gösterilir.")
        self.runner = runner
        self.btn = QPushButton("Yenile"); self.btn.clicked.connect(self.refresh)
        self.status = QLabel("Henüz okunmadı."); self.status.setObjectName("muted")
        self.body.addWidget(self.btn); self.body.addWidget(self.status)
        self.cards: list[Card] = []
        self._loaded = False

    def on_activated(self, active: bool) -> None:
        if active and not self._loaded:
            self.refresh()

    def refresh(self) -> None:
        self.btn.setEnabled(False); self.status.setText("Okunuyor… (WMI birkaç saniye sürebilir)")
        self.runner.submit(collect_system_info, callback=self._done, errback=self._failed)

    def _failed(self, e: Exception) -> None:
        self.btn.setEnabled(True); self.status.setText(f"Okuma hatası: {e}")

    def _done(self, info: dict[str, Any]) -> None:
        self._loaded = True
        self.btn.setEnabled(True)
        self.status.setText(f"Kaynak: {info['source']}")
        for c in self.cards:
            c.setParent(None); c.deleteLater()
        self.cards.clear()
        for title, rows in info["sections"].items():
            card = Card(title)
            kv = KeyValueGrid()
            for i, (k, v) in enumerate(rows):
                kv.add_row(str(i), k)
                kv.set(str(i), "Erişilemedi" if v is None or v == "" else str(v),
                       None if v not in (None, "") else "#8793a4")
            card.lay.addWidget(kv)
            self.body.insertWidget(self.body.count(), card)
            self.cards.append(card)
