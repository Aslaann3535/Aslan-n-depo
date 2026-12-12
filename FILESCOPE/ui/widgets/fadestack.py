"""Sayfa geçişinde yumuşak solma animasyonu olan QStackedWidget."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect, QStackedWidget


class FadeStack(QStackedWidget):
    def __init__(self, parent=None, duration: int = 180):
        super().__init__(parent)
        self._duration = duration
        self._anim: QPropertyAnimation | None = None

    def set_index_animated(self, index: int) -> None:
        if index == self.currentIndex():
            return
        self.setCurrentIndex(index)
        w = self.currentWidget()
        if w is None or self._duration <= 0:
            return
        eff = QGraphicsOpacityEffect(w)
        eff.setOpacity(0.0)
        w.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", w)
        anim.setDuration(self._duration)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda w=w: w.setGraphicsEffect(None))
        self._anim = anim
        anim.start()
