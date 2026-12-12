"""System Health: sensörler, SMART, gerçek verilerle rapor ve rapor geçmişi (SQLite)."""
from __future__ import annotations

import time
from typing import Any, Optional

from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QTextEdit, QWidget)
from PySide6.QtCore import Qt

from core.database import Database
from core.health import collect_health, render_report
from core.workers import TaskRunner
from .base_page import BasePage
from .widgets.basic import Card


class HealthPage(BasePage):
    def __init__(self, runner: TaskRunner, db: Database) -> None:
        super().__init__("System Health",
                         "Erişilebilir sensörler ve SMART bilgileriyle gerçek ölçümlere dayalı rapor. "
                         "Okunamayan değerler uydurulmaz.")
        self.runner, self.db = runner, db
        self._sensors: Optional[dict] = None
        bar = QHBoxLayout()
        self.btn = QPushButton("Rapor oluştur"); self.btn.setObjectName("primary")
        self.btn_save = QPushButton("Dışa aktar (.txt)…"); self.btn_save.setEnabled(False)
        self.status = QLabel(""); self.status.setObjectName("muted")
        bar.addWidget(self.btn); bar.addWidget(self.btn_save); bar.addStretch(1); bar.addWidget(self.status)
        self.add_layout(bar)
        rc = Card("Rapor")
        self.text = QTextEdit(); self.text.setReadOnly(True); self.text.setMinimumHeight(380)
        self.text.setPlaceholderText("“Rapor oluştur” düğmesine basın.")
        rc.lay.addWidget(self.text)
        self.body.addWidget(rc)
        hc = Card("Rapor geçmişi")
        self.hist = QListWidget(); self.hist.setMinimumHeight(140)
        hc.lay.addWidget(self.hist)
        self.body.addWidget(hc); self.body.addStretch(1)
        self.btn.clicked.connect(self.generate)
        self.btn_save.clicked.connect(self.export)
        self.hist.itemClicked.connect(self.open_history)
        self._refresh_history()

    def on_sensors(self, s: dict) -> None:
        self._sensors = s

    def generate(self) -> None:
        self.btn.setEnabled(False); self.status.setText("Ölçüm yapılıyor… (SMART okuması birkaç sn sürebilir)")
        self.runner.submit(collect_health, self.db, self._sensors, callback=self._done, errback=self._failed)

    def _failed(self, e: Exception) -> None:
        self.btn.setEnabled(True); self.status.setText(f"Hata: {e}")

    def _done(self, data: dict[str, Any]) -> None:
        body = render_report(data)
        title = time.strftime("Sağlık raporu %Y-%m-%d %H:%M", time.localtime(data["time"]))
        try:
            self.db.add_report(title, body, data)
        except Exception as e:
            QMessageBox.warning(self, "Rapor kaydedilemedi", str(e))
        self.text.setPlainText(body)
        self.btn.setEnabled(True); self.btn_save.setEnabled(True)
        self.status.setText("Rapor oluşturuldu ve geçmişe kaydedildi.")
        self._refresh_history()

    def _refresh_history(self) -> None:
        self.hist.clear()
        for r in self.db.list_reports(30):
            it = QListWidgetItem(r["title"]); it.setData(Qt.UserRole, r["id"])
            self.hist.addItem(it)

    def open_history(self, item: QListWidgetItem) -> None:
        r = self.db.get_report(item.data(Qt.UserRole))
        if r:
            self.text.setPlainText(r["body"]); self.btn_save.setEnabled(True)

    def export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Raporu kaydet", "pulse_rapor.txt", "Metin (*.txt)")
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.text.toPlainText())
                self.status.setText(f"Kaydedildi: {path}")
            except OSError as e:
                QMessageBox.warning(self, "Kaydedilemedi", str(e))
