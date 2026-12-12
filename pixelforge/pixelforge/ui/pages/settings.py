from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QLineEdit, QMessageBox, QSpinBox, QVBoxLayout, QWidget

from pixelforge.ai.base import normalize_url
from pixelforge.core import paths
from pixelforge.core.app import AppContext
from pixelforge.core.errors import ProviderError
from pixelforge.ui.components import Card, PageHeader, StatusLabel, button, label


class SettingsPage(QWidget):
    saved = Signal()

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(20)
        lay.addWidget(PageHeader("Settings", "Saved automatically to the local database when you click Save."))

        card = Card("General")
        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.url = QLineEdit()
        self.timeout = QSpinBox()
        self.timeout.setRange(2, 300)
        self.timeout.setSuffix(" s")
        data = QLineEdit(str(paths.data_dir()))
        data.setReadOnly(True)
        form.addRow("Ollama URL", self.url)
        form.addRow("AI request timeout", self.timeout)
        form.addRow("Data folder", data)
        card.body.addLayout(form)
        self.status = StatusLabel()
        card.body.addWidget(self.status)
        card.body.addWidget(button("Save Settings", self.save, "primary"))
        lay.addWidget(card)
        lay.addStretch()
        self.refresh()

    def refresh(self) -> None:
        self.url.setText(self.ctx.settings.get("ollama.base_url"))
        self.timeout.setValue(self.ctx.settings.get_int("ai.timeout_seconds"))
        self.status.show_status("", None)

    def save(self) -> None:
        try:
            url = normalize_url(self.url.text())
        except ProviderError as exc:
            QMessageBox.warning(self, "Invalid URL", str(exc))
            return
        self.ctx.settings.set("ollama.base_url", url)
        self.ctx.settings.set("ai.timeout_seconds", str(self.timeout.value()))
        self.url.setText(url)
        self.status.show_status("Settings saved.", True)
        self.saved.emit()
