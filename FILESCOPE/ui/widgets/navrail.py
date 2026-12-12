"""Sol gezinti rayı: 'scope' amblemi + ikonlu sayfa düğmeleri."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QButtonGroup, QFrame, QLabel, QVBoxLayout, QWidget

from config import APP_NAME, APP_VERSION

from .. import theme
from . import icons


class BrandMark(QWidget):
    """Eşmerkezli halkalar + mavi nokta: uygulamanın amblemi."""

    def __init__(self, size: int = 34, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = theme.current()
        c = QPointF(self.width() / 2, self.height() / 2)
        r = self.width() / 2 - 2
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(pal["faint"]), 1.4))
        p.drawEllipse(c, r, r)
        p.setPen(QPen(QColor(pal["muted"]), 1.4))
        p.drawEllipse(c, r * 0.62, r * 0.62)
        p.setPen(QPen(QColor(pal["accent"]), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 60 * 16, 90 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal["accent"]))
        p.drawEllipse(c, r * 0.2, r * 0.2)


class NavButton(QAbstractButton):
    def __init__(self, icon_name: str, text: str, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(42)
        self._hover = False

    def sizeHint(self):  # noqa: N802
        return QSize(180, 42)

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        pal = theme.current()
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self.isChecked():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal["accent_dim"]))
            p.drawRoundedRect(r, 10, 10)
            p.setBrush(QColor(pal["accent"]))
            p.drawRoundedRect(QRectF(0, 11, 3.5, self.height() - 22), 1.75, 1.75)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal["surface2"]))
            p.drawRoundedRect(r, 10, 10)
        col = pal["text"] if self.isChecked() else (pal["text"] if self._hover else pal["muted"])
        px = icons.pixmap(self.icon_name, pal["accent_hover"] if self.isChecked() and pal["dark"] else
                          (pal["accent"] if self.isChecked() else col), 20)
        p.drawPixmap(16, (self.height() - 20) // 2, px)
        p.setPen(QColor(col))
        f = theme.ui_font(10)
        f.setBold(self.isChecked())
        p.setFont(f)
        p.drawText(QRectF(46, 0, self.width() - 52, self.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


class NavRail(QFrame):
    pageRequested = Signal(int)

    def __init__(self, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.setObjectName("Rail")
        self.setFixedWidth(216)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 20, 14, 14)
        lay.setSpacing(4)
        brand = QWidget()
        from PySide6.QtWidgets import QHBoxLayout
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(6, 0, 0, 0)
        bl.setSpacing(10)
        bl.addWidget(BrandMark())
        name = QLabel(APP_NAME)
        f = theme.ui_font(12)
        f.setBold(True)
        f.setLetterSpacing(f.SpacingType.AbsoluteSpacing, 2.2)
        name.setFont(f)
        bl.addWidget(name)
        bl.addStretch(1)
        lay.addWidget(brand)
        lay.addSpacing(22)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[NavButton] = []
        for i, (icon_name, text) in enumerate(items):
            b = NavButton(icon_name, text)
            self.group.addButton(b, i)
            self.buttons.append(b)
            lay.addWidget(b)
        self.group.idClicked.connect(self.pageRequested.emit)
        lay.addStretch(1)
        ver = QLabel(f"v{APP_VERSION}")
        ver.setProperty("role", "faint")
        lay.addWidget(ver)

    def set_current(self, i: int) -> None:
        self.buttons[i].setChecked(True)
