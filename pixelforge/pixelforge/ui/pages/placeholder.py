from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from pixelforge.ui.components import Card, PageHeader, label


class PlannedPage(QWidget):
    """Honest page for modules that are not built yet: no controls, no fake actions."""

    def __init__(self, title: str, description: str) -> None:
        super().__init__()
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(20)
        lay.addWidget(PageHeader(title, description))
        card = Card("Not available yet")
        card.body.addWidget(label("This module is planned for a later milestone. "
                                  "Version 0.1 covers projects, settings and AI provider setup.", "muted"))
        lay.addWidget(card)
        lay.addStretch()
