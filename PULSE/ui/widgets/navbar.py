"""Sol gezinme menüsü: animasyonlu hover + seçili vurgu çubuğu."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QAbstractButton, QFrame, QLabel, QVBoxLayout, QWidget

from . import theme
from .icons import draw_icon


class NavButton(QAbstractButton):
    def __init__(self, icon: str, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.icon_name = icon
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(42)
        self._hover = 0.0
        self._sel = 0.0
        self._ha = QVariantAnimation(self, duration=160, easingCurve=QEasingCurve.OutCubic)
        self._ha.valueChanged.connect(self._set_hover)
        self._sa = QVariantAnimation(self, duration=220, easingCurve=QEasingCurve.OutCubic)
        self._sa.valueChanged.connect(self._set_sel)
        self.toggled.connect(self._on_toggled)

    def _set_hover(self, v) -> None:
        self._hover = float(v); self.update()

    def _set_sel(self, v) -> None:
        self._sel = float(v); self.update()

    def _on_toggled(self, on: bool) -> None:
        self._sa.stop(); self._sa.setStartValue(self._sel); self._sa.setEndValue(1.0 if on else 0.0)
        self._sa.start()

    def enterEvent(self, e) -> None:
        self._ha.stop(); self._ha.setStartValue(self._hover); self._ha.setEndValue(1.0); self._ha.start()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:
        self._ha.stop(); self._ha.setStartValue(self._hover); self._ha.setEndValue(0.0); self._ha.start()
        super().leaveEvent(e)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg = QColor(theme.ACCENT)
        bg.setAlphaF(0.16 * self._sel + 0.07 * self._hover * (1 - self._sel))
        p.setPen(Qt.NoPen); p.setBrush(bg)
        p.drawRoundedRect(QRectF(8, 2, self.width() - 16, self.height() - 4), 9, 9)
        # sol vurgu çubuğu
        if self._sel > 0.01:
            bar = QColor(theme.ACCENT_HI); bar.setAlphaF(self._sel)
            h = (self.height() - 18) * self._sel
            p.setBrush(bar)
            p.drawRoundedRect(QRectF(0, (self.height() - h) / 2, 3.5, h), 2, 2)
        base = QColor(theme.MUTED); hi = QColor(theme.TEXT)
        t = max(self._sel, self._hover * 0.7)
        col = QColor(int(base.red() + (hi.red() - base.red()) * t), int(base.green() + (hi.green() - base.green()) * t),
                     int(base.blue() + (hi.blue() - base.blue()) * t))
        if self._sel > 0.5:
            col = QColor(theme.ACCENT_HI)
        draw_icon(p, self.icon_name, QRectF(20, (self.height() - 20) / 2, 20, 20), col)
        p.setPen(col)
        f = QFont(theme.FONT_FAMILY); f.setPixelSize(13); f.setWeight(QFont.DemiBold if self.isChecked() else QFont.Normal)
        p.setFont(f)
        p.drawText(QRectF(52, 0, self.width() - 60, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class NavBar(QFrame):
    selected = Signal(int)

    def __init__(self, items: list[tuple[str, str]], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(208)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 14, 0, 14)
        lay.setSpacing(2)
        cap = QLabel("MODÜLLER")
        cap.setObjectName("note")
        cap.setContentsMargins(22, 4, 0, 6)
        lay.addWidget(cap)
        self.buttons: list[NavButton] = []
        for i, (icon, text) in enumerate(items):
            b = NavButton(icon, text)
            b.clicked.connect(lambda _=False, i=i: self.select(i))
            lay.addWidget(b)
            self.buttons.append(b)
        lay.addStretch(1)
        ver = QLabel("PULSE 1.0")
        ver.setObjectName("note")
        ver.setContentsMargins(22, 0, 0, 0)
        lay.addWidget(ver)

    def select(self, index: int, emit: bool = True) -> None:
        for i, b in enumerate(self.buttons):
            b.setChecked(i == index)
        if emit:
            self.selected.emit(index)
