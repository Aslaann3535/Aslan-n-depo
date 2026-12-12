"""Kodla çizilen minimal çizgi ikonlar (harici dosya gerektirmez)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _pen(color: QColor, w: float = 1.7) -> QPen:
    p = QPen(color, w)
    p.setCapStyle(Qt.RoundCap)
    p.setJoinStyle(Qt.RoundJoin)
    return p


def draw_icon(p: QPainter, name: str, r: QRectF, color: QColor) -> None:
    """r: ikonun çizileceği kare alan."""
    p.save()
    p.translate(r.topLeft())
    s = r.width() / 24.0
    p.scale(s, s)
    p.setPen(_pen(color))
    p.setBrush(Qt.NoBrush)
    if name == "dashboard":
        for x, y in ((3, 3), (13, 3), (3, 13), (13, 13)):
            p.drawRoundedRect(QRectF(x, y, 8, 8), 2, 2)
    elif name == "cpu":
        p.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)
        p.drawRect(QRectF(9.5, 9.5, 5, 5))
        for i in (9, 15):
            p.drawLine(QPointF(i, 3), QPointF(i, 6)); p.drawLine(QPointF(i, 18), QPointF(i, 21))
            p.drawLine(QPointF(3, i), QPointF(6, i)); p.drawLine(QPointF(18, i), QPointF(21, i))
    elif name == "gpu":
        p.drawRoundedRect(QRectF(2.5, 6, 19, 10), 2, 2)
        p.drawEllipse(QPointF(9, 11), 3, 3)
        p.drawLine(QPointF(15, 9), QPointF(19, 9)); p.drawLine(QPointF(15, 13), QPointF(19, 13))
        p.drawLine(QPointF(5, 16), QPointF(5, 19)); p.drawLine(QPointF(9, 16), QPointF(9, 19))
    elif name == "ram":
        p.drawRoundedRect(QRectF(2.5, 7, 19, 8), 1.5, 1.5)
        for x in (6, 10, 14, 18):
            p.drawLine(QPointF(x, 10), QPointF(x, 12))
        for x in (5, 8.5, 12, 15.5, 19):
            p.drawLine(QPointF(x, 15), QPointF(x, 18))
    elif name == "disk":
        p.drawRoundedRect(QRectF(3, 5, 18, 14), 3, 3)
        p.drawEllipse(QPointF(12, 12), 3.5, 3.5)
        p.drawPoint(QPointF(17.5, 15.5))
    elif name == "network":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawEllipse(QPointF(12, 12), 4, 9)
        p.drawLine(QPointF(3, 12), QPointF(21, 12))
    elif name == "process":
        for i, w in enumerate((16, 11, 14)):
            y = 6 + i * 6
            p.drawLine(QPointF(4, y), QPointF(4 + w, y))
        p.drawPoint(QPointF(20, 6))
    elif name == "startup":
        path = QPainterPath()
        path.arcMoveTo(QRectF(4, 4, 16, 16), 125)
        path.arcTo(QRectF(4, 4, 16, 16), 125, -250)
        p.drawPath(path)
        p.drawLine(QPointF(12, 2.5), QPointF(12, 11))
    elif name == "info":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawLine(QPointF(12, 11), QPointF(12, 17)); p.drawPoint(QPointF(12, 7.6))
    elif name == "health":
        path = QPainterPath()
        path.moveTo(2, 12); path.lineTo(7, 12); path.lineTo(9.5, 6); path.lineTo(13, 18)
        path.lineTo(15.5, 12); path.lineTo(22, 12)
        p.drawPath(path)
    elif name == "pulse":  # logo
        p.setPen(_pen(color, 2.2))
        path = QPainterPath()
        path.moveTo(1.5, 12); path.lineTo(6, 12); path.lineTo(8.5, 5); path.lineTo(12.5, 19)
        path.lineTo(15.5, 9); path.lineTo(17, 12); path.lineTo(22.5, 12)
        p.drawPath(path)
    p.restore()


def make_pixmap(name: str, color: str | QColor, size: int = 22, dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    draw_icon(p, name, QRectF(0, 0, size, size), QColor(color))
    p.end()
    return pm


def make_icon(name: str, color: str = "#e7ebf1", size: int = 22) -> QIcon:
    return QIcon(make_pixmap(name, color, size))
