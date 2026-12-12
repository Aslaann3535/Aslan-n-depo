"""Temel yapı taşları: Card, KeyValueGrid, Chip, yardımcı fonksiyonlar."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel,
                               QScrollArea, QVBoxLayout, QWidget)

from . import theme


def label(text: str = "", name: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lb


class Card(QFrame):
    """Yuvarlatılmış modern kart: isteğe bağlı başlık + içerik düzeni."""

    def __init__(self, title: str = "", parent: Optional[QWidget] = None, shadow: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 14)
        self.lay.setSpacing(10)
        self.title_label: Optional[QLabel] = None
        if title:
            self.title_label = QLabel(title)
            self.title_label.setObjectName("h2")
            self.lay.addWidget(self.title_label)
        if shadow:
            eff = QGraphicsDropShadowEffect(self)
            eff.setBlurRadius(24)
            eff.setOffset(0, 4)
            eff.setColor(QColor(0, 0, 0, 120))
            self.setGraphicsEffect(eff)


class KeyValueGrid(QWidget):
    """Etiket: değer satırları; değerler anahtarla güncellenir."""

    def __init__(self, rows: list[tuple[str, str]] | None = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(1, 1)
        self._vals: dict[str, QLabel] = {}
        for key, text in rows or []:
            self.add_row(key, text)

    def add_row(self, key: str, caption: str) -> QLabel:
        r = self.grid.rowCount()
        k = QLabel(caption)
        k.setObjectName("muted")
        v = QLabel("—")
        v.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.setWordWrap(True)
        v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.grid.addWidget(k, r, 0, Qt.AlignTop)
        self.grid.addWidget(v, r, 1)
        self._vals[key] = v
        return v

    def set(self, key: str, text: str, color: Optional[str] = None) -> None:
        lb = self._vals.get(key)
        if lb is None:
            return
        if lb.text() != text:
            lb.setText(text)
        lb.setStyleSheet(f"color: {color};" if color else "")

    def clear(self) -> None:
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._vals.clear()


class Chip(QFrame):
    """Küçük durum rozeti: renkli nokta + metin."""

    def __init__(self, text: str = "", color: str = theme.MUTED, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("chip")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 12, 4)
        lay.setSpacing(7)
        self.dot = QLabel()
        self.dot.setFixedSize(8, 8)
        self.text = QLabel(text)
        lay.addWidget(self.dot)
        lay.addWidget(self.text)
        self.set(text, color)

    def set(self, text: str, color: str) -> None:
        self.text.setText(text)
        self.dot.setStyleSheet(f"background: {color}; border-radius: 4px;")


def scrollable(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setWidget(inner)
    return sa
