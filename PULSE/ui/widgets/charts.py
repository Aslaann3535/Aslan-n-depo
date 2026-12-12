"""Gerçek zamanlı geçmiş grafiği (pyqtgraph) ve animasyonlu dairesel gösterge."""
from __future__ import annotations

from collections import deque
from typing import Callable, Optional, Sequence

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import theme

pg.setConfigOptions(antialias=True, background=None, foreground=theme.MUTED)


class _Axis(pg.AxisItem):
    def __init__(self, *a, fmt: Optional[Callable[[float], str]] = None, **kw):
        super().__init__(*a, **kw)
        self._fmt = fmt

    def tickStrings(self, values, scale, spacing):
        if self._fmt:
            return [self._fmt(v) for v in values]
        return super().tickStrings(values, scale, spacing)


class HistoryChart(pg.PlotWidget):
    """Kayan pencere çizgi grafiği. push() her örnekte çağrılır; görünmezken yalnızca veri saklar."""

    def __init__(self, series: Sequence[tuple[str, str]] = (("", theme.ACCENT_HI),), y_max: Optional[float] = 100.0,
                 fmt: Optional[Callable[[float], str]] = None, max_points: int = 120, mini: bool = False,
                 fill: bool = True, legend: bool = False, parent: Optional[QWidget] = None) -> None:
        left = _Axis("left", fmt=fmt)
        bottom = _Axis("bottom", fmt=lambda v: f"{abs(v):.0f} sn" if v else "şimdi")
        super().__init__(parent, axisItems={"left": left, "bottom": bottom})
        self.setBackground(QColor(theme.CARD))
        self.setMenuEnabled(False)
        self.setMouseEnabled(False, False)
        self.hideButtons()
        self.setFrameShape(self.Shape.NoFrame)
        self.y_max = y_max
        self.interval = 1.0
        self.max_points = max_points
        self.mini = mini
        self._data = [deque(maxlen=max_points) for _ in series]
        pi = self.getPlotItem()
        pi.setContentsMargins(0, 0, 0, 0)
        if mini:
            pi.hideAxis("left"); pi.hideAxis("bottom")
        else:
            pi.showGrid(x=False, y=True, alpha=0.12)
            for ax in ("left", "bottom"):
                a = pi.getAxis(ax)
                a.setPen(pg.mkPen(theme.BORDER))
                a.setTextPen(pg.mkPen(theme.MUTED))
                a.setStyle(tickLength=-4)
            left.setWidth(58)
        self._curves = []
        if legend:
            pi.addLegend(offset=(10, 6), labelTextColor=theme.TEXT, brush=pg.mkBrush(20, 25, 32, 200),
                         pen=pg.mkPen(None))
        for name, color in series:
            c = QColor(color)
            fillc = QColor(c); fillc.setAlpha(55 if fill and len(series) == 1 else 0)
            curve = pi.plot(pen=pg.mkPen(c, width=2 if not mini else 1.6), name=name or None,
                            fillLevel=0 if fillc.alpha() else None, brush=pg.mkBrush(fillc))
            self._curves.append(curve)
        pi.setXRange(-(max_points - 1) * self.interval, 0, padding=0)
        pi.setYRange(0, y_max or 1, padding=0)
        pi.setLimits(xMin=None, xMax=None)

    # ------------------------------------------------------------------
    def set_interval(self, seconds: float) -> None:
        self.interval = max(0.1, float(seconds))
        self.getPlotItem().setXRange(-(self.max_points - 1) * self.interval, 0, padding=0)
        self._redraw()

    def push(self, values) -> None:
        if not isinstance(values, (list, tuple)):
            values = [values]
        for d, v in zip(self._data, values):
            d.append(np.nan if v is None else float(v))
        if self.isVisible():
            self._redraw()

    def clear_data(self) -> None:
        for d in self._data:
            d.clear()
        self._redraw()

    def _redraw(self) -> None:
        top = 0.0
        for d, curve in zip(self._data, self._curves):
            n = len(d)
            if not n:
                curve.setData([], [])
                continue
            y = np.fromiter(d, dtype=float, count=n)
            x = (np.arange(n) - (n - 1)) * self.interval
            curve.setData(x, y, connect="finite")
            if np.isfinite(y).any():
                top = max(top, float(np.nanmax(y)))
        if self.y_max is None:
            self.getPlotItem().setYRange(0, max(top * 1.25, 1.0), padding=0)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._redraw()


class CircularGauge(QWidget):
    """270° yay gösterge; değer animasyonla değişir, renk yüke göre değişir."""

    def __init__(self, caption: str = "", parent: Optional[QWidget] = None, size: int = 150,
                 warn: float = 70, bad: float = 90) -> None:
        super().__init__(parent)
        self.setMinimumSize(size, size)
        self._value = 0.0
        self._known = False
        self._text = "—"
        self._caption = caption
        self._warn, self._bad = warn, bad
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(450)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_value(self) -> float:
        return self._value

    def set_value(self, v: float) -> None:
        self._value = v
        self.update()

    value = Property(float, get_value, set_value)

    def set_target(self, pct: Optional[float], text: Optional[str] = None, caption: Optional[str] = None) -> None:
        if caption is not None:
            self._caption = caption
        if pct is None:
            self._known = False
            self._text = text or "—"
            self._anim.stop()
            self._value = 0.0
            self.update()
            return
        self._known = True
        self._text = text if text is not None else f"{pct:.0f}%"
        if self.isVisible():
            self._anim.stop()
            self._anim.setStartValue(self._value)
            self._anim.setEndValue(max(0.0, min(100.0, pct)))
            self._anim.start()
        else:
            self._value = max(0.0, min(100.0, pct))
            self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        th = max(8.0, side * 0.075)
        r = QRectF((self.width() - side) / 2 + th, (self.height() - side) / 2 + th, side - 2 * th, side - 2 * th)
        track = QPen(QColor("#1b222c"), th); track.setCapStyle(Qt.RoundCap)
        p.setPen(track)
        p.drawArc(r, 225 * 16, -270 * 16)
        if self._known:
            col = QColor(theme.level_color(self._value, self._warn, self._bad))
            pen = QPen(col, th); pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            span = int(-270 * 16 * self._value / 100.0)
            if span:
                p.drawArc(r, 225 * 16, span)
        p.setPen(QColor(theme.TEXT if self._known else theme.MUTED))
        f = QFont(theme.FONT_FAMILY); f.setPixelSize(int(side * 0.19)); f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.drawText(self.rect().adjusted(0, -int(side * 0.05), 0, 0), Qt.AlignCenter, self._text)
        if self._caption:
            p.setPen(QColor(theme.MUTED))
            f2 = QFont(theme.FONT_FAMILY); f2.setPixelSize(max(10, int(side * 0.085)))
            p.setFont(f2)
            p.drawText(self.rect().adjusted(0, int(side * 0.28), 0, 0), Qt.AlignHCenter | Qt.AlignVCenter,
                       self._caption)
