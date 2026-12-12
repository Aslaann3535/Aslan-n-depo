"""Minimal çizgi ikonlar (QPainter ile çizilir; harici dosya gerektirmez)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_cache: dict = {}


def _draw(name: str, p: QPainter) -> None:  # 24x24 koordinat sistemi
    r = QRectF
    if name == "dashboard":
        for x, y, w, h in ((3, 3, 8, 10), (13, 3, 8, 6), (13, 11, 8, 10), (3, 15, 8, 6)):
            p.drawRoundedRect(r(x, y, w, h), 2, 2)
    elif name == "analysis":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawEllipse(QPointF(12, 12), 4.5, 4.5)
        p.drawLine(QPointF(12, 12), QPointF(18.5, 5.5))
    elif name == "duplicates":
        p.drawRoundedRect(r(8, 8, 12, 12), 2.5, 2.5)
        path = QPainterPath()
        path.moveTo(16, 5); path.lineTo(16, 5.5)
        path = QPainterPath()
        path.moveTo(5, 16); path.lineTo(5, 6.5); path.quadTo(5, 4, 7.5, 4); path.lineTo(16, 4)
        p.drawPath(path)
    elif name == "large":
        p.drawRoundedRect(r(3, 4, 18, 5), 1.5, 1.5)
        path = QPainterPath()
        path.moveTo(5, 9); path.lineTo(5, 19); path.quadTo(5, 20, 6, 20); path.lineTo(18, 20)
        path.quadTo(19, 20, 19, 19); path.lineTo(19, 9)
        p.drawPath(path)
        p.drawLine(QPointF(10, 13), QPointF(14, 13))
    elif name == "explorer" or name == "folder":
        path = QPainterPath()
        path.moveTo(3, 7); path.quadTo(3, 5, 5, 5); path.lineTo(9, 5); path.lineTo(11, 7.5)
        path.lineTo(19, 7.5); path.quadTo(21, 7.5, 21, 9.5); path.lineTo(21, 17)
        path.quadTo(21, 19, 19, 19); path.lineTo(5, 19); path.quadTo(3, 19, 3, 17); path.closeSubpath()
        p.drawPath(path)
    elif name == "history":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawLine(QPointF(12, 7), QPointF(12, 12))
        p.drawLine(QPointF(12, 12), QPointF(15.5, 14))
    elif name == "settings":
        for y, kx in ((6, 15), (12, 8), (18, 16)):
            p.drawLine(QPointF(3, y), QPointF(21, y))
            p.setBrush(p.pen().color())
            p.drawEllipse(QPointF(kx, y), 2.4, 2.4)
            p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "play":
        path = QPainterPath()
        path.moveTo(7, 4.5); path.lineTo(19, 12); path.lineTo(7, 19.5); path.closeSubpath()
        p.drawPath(path)
    elif name == "stop":
        p.drawRoundedRect(r(6, 6, 12, 12), 2, 2)
    elif name == "refresh":
        p.drawArc(r(4, 4, 16, 16), 40 * 16, 270 * 16)
        p.drawLine(QPointF(18.5, 3.5), QPointF(19.5, 8.5))
        p.drawLine(QPointF(19.5, 8.5), QPointF(14.5, 8.8))
    elif name == "export":
        p.drawLine(QPointF(12, 15), QPointF(12, 4))
        p.drawLine(QPointF(12, 4), QPointF(8, 8))
        p.drawLine(QPointF(12, 4), QPointF(16, 8))
        path = QPainterPath()
        path.moveTo(4, 14); path.lineTo(4, 19); path.quadTo(4, 20, 5, 20); path.lineTo(19, 20)
        path.quadTo(20, 20, 20, 19); path.lineTo(20, 14)
        p.drawPath(path)
    elif name == "trash":
        p.drawLine(QPointF(4, 7), QPointF(20, 7))
        p.drawLine(QPointF(9, 7), QPointF(9, 4.5)); p.drawLine(QPointF(15, 7), QPointF(15, 4.5))
        p.drawLine(QPointF(9, 4.5), QPointF(15, 4.5))
        p.drawRoundedRect(r(6, 7, 12, 13), 2, 2)
    elif name == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 6.5, 6.5)
        p.drawLine(QPointF(15.5, 15.5), QPointF(20, 20))
    elif name == "open":
        p.drawRoundedRect(r(4, 7, 13, 13), 2, 2)
        p.drawLine(QPointF(12, 12), QPointF(20, 4))
        p.drawLine(QPointF(14, 4), QPointF(20, 4)); p.drawLine(QPointF(20, 4), QPointF(20, 10))
    elif name == "info":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawLine(QPointF(12, 11), QPointF(12, 16.5))
        p.drawPoint(QPointF(12, 7.8))
    elif name == "up":
        p.drawLine(QPointF(12, 19), QPointF(12, 6)); p.drawLine(QPointF(12, 6), QPointF(7, 11))
        p.drawLine(QPointF(12, 6), QPointF(17, 11))
    elif name == "back":
        p.drawLine(QPointF(19, 12), QPointF(5, 12)); p.drawLine(QPointF(5, 12), QPointF(11, 6))
        p.drawLine(QPointF(5, 12), QPointF(11, 18))
    elif name == "compare":
        p.drawLine(QPointF(4, 8), QPointF(20, 8)); p.drawLine(QPointF(20, 8), QPointF(16, 4))
        p.drawLine(QPointF(20, 16), QPointF(4, 16)); p.drawLine(QPointF(4, 16), QPointF(8, 20))
    elif name == "check":
        p.drawLine(QPointF(5, 13), QPointF(10, 18)); p.drawLine(QPointF(10, 18), QPointF(19, 7))
    elif name == "plus":
        p.drawLine(QPointF(12, 5), QPointF(12, 19)); p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif name == "minus":
        p.drawLine(QPointF(5, 12), QPointF(19, 12))


def pixmap(name: str, color: str = "#FFFFFF", size: int = 20, dpr: float = 2.0, width: float = 1.8) -> QPixmap:
    key = (name, color, size, dpr, width)
    if key in _cache:
        return _cache[key]
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    p.scale(size / 24.0, size / 24.0)
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _draw(name, p)
    p.end()
    _cache[key] = px
    return px


def icon(name: str, color: str = "#FFFFFF", size: int = 20) -> QIcon:
    return QIcon(pixmap(name, color, size))
