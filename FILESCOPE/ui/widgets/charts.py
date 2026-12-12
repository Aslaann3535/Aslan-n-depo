"""Özel çizimli grafikler: halka göstergesi, güneş patlaması (sunburst), kategori çubukları, eğilim çizgisi."""
from __future__ import annotations

import math
import os

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QVBoxLayout, QWidget

from core.formatting import human_size

from .. import theme


class RingGauge(QWidget):
    """İnce halkalı doluluk göstergesi; değer değişince akıcı animasyon."""

    def __init__(self, parent=None, thickness: float = 12):
        super().__init__(parent)
        self._value = 0.0
        self._thickness = thickness
        self.center_text = ""
        self.sub_text = ""
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(650)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setMinimumSize(90, 90)

    def get_value(self) -> float:
        return self._value

    def set_value(self, v: float) -> None:
        self._value = max(0.0, min(1.0, v))
        self.update()

    value = Property(float, get_value, set_value)

    def animate_to(self, v: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(max(0.0, min(1.0, v)))
        self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = theme.current()
        side = min(self.width(), self.height())
        t = self._thickness
        rect = QRectF((self.width() - side) / 2 + t / 2 + 1, (self.height() - side) / 2 + t / 2 + 1,
                      side - t - 2, side - t - 2)
        pen = QPen(QColor(pal["surface2"]), t)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 0, 360 * 16)
        if self._value > 0.001:
            pen.setColor(QColor(pal["accent"]))
            p.setPen(pen)
            p.drawArc(rect, 90 * 16, int(-self._value * 360 * 16))
        p.setPen(QColor(pal["text"]))
        f = theme.mono_font(max(10, int(side / 6.5)))
        f.setBold(True)
        p.setFont(f)
        r = self.rect()
        if self.sub_text:
            p.drawText(QRectF(r.x(), r.y(), r.width(), r.height() / 2 + side * 0.06), Qt.AlignmentFlag.AlignHCenter
                       | Qt.AlignmentFlag.AlignBottom, self.center_text)
            p.setPen(QColor(pal["muted"]))
            sf = theme.ui_font(max(8, int(side / 14)))
            p.setFont(sf)
            p.drawText(QRectF(r.x(), r.y() + r.height() / 2 + side * 0.08, r.width(), r.height() / 2),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, self.sub_text)
        else:
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.center_text)


class UsageBar(QWidget):
    """İnce yatay doluluk çubuğu."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fraction = 0.0
        self.setFixedHeight(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_fraction(self, f: float) -> None:
        self.fraction = max(0.0, min(1.0, f))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = theme.current()
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal["surface2"]))
        p.drawRoundedRect(r, 4, 4)
        if self.fraction > 0:
            p.setBrush(QColor(pal["accent"]))
            p.drawRoundedRect(QRectF(r.x(), r.y(), max(8.0, r.width() * self.fraction), r.height()), 4, 4)


class CategoryBars(QWidget):
    """Kategori başına yatay çubuklar: etiket | çubuk | boyut."""

    ROW = 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[tuple[str, int, int]] = []   # (ad, boyut, adet)
        self.setMinimumHeight(self.ROW)

    def set_rows(self, rows: list[tuple[str, int, int]]) -> None:
        self.rows = sorted(rows, key=lambda r: r[1], reverse=True)
        self.setMinimumHeight(max(self.ROW, self.ROW * len(self.rows)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = theme.current()
        if not self.rows:
            p.setPen(QColor(pal["faint"]))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Veri yok")
            return
        top = max(r[1] for r in self.rows) or 1
        total = sum(r[1] for r in self.rows) or 1
        label_w, size_w = 78, 150
        bar_x = label_w + 8
        bar_w = max(20, self.width() - bar_x - size_w)
        for i, (name, size, count) in enumerate(self.rows):
            y = i * self.ROW
            p.setPen(QColor(pal["text"]))
            p.setFont(theme.ui_font(10))
            p.drawText(QRectF(0, y, label_w, self.ROW), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal["surface2"]))
            p.drawRoundedRect(QRectF(bar_x, y + 11, bar_w, 8), 4, 4)
            p.setBrush(QColor(theme.CHART_COLORS[i % len(theme.CHART_COLORS)]))
            p.drawRoundedRect(QRectF(bar_x, y + 11, max(4.0, bar_w * size / top), 8), 4, 4)
            p.setPen(QColor(pal["muted"]))
            p.setFont(theme.mono_font(9))
            p.drawText(QRectF(bar_x + bar_w + 8, y, size_w - 8, self.ROW),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                       f"{human_size(size)}  {size / total * 100:.0f}%")


class Sunburst(QWidget):
    """Klasör boyutlarını eşmerkezli halkalar olarak gösterir ('radar' görünümü)."""

    segmentClicked = Signal(str)

    def __init__(self, parent=None, max_depth: int = 3):
        super().__init__(parent)
        self.segments: list[dict] = []
        self.max_depth = max_depth
        self.center_title = ""
        self.center_sub = ""
        self._hover = -1
        self._selected = ""
        self.setMouseTracking(True)
        self.setMinimumSize(240, 240)

    def set_data(self, segments: list[dict], title: str, sub: str) -> None:
        self.segments, self.center_title, self.center_sub = segments, title, sub
        self._hover = -1
        self.update()

    def select(self, path: str) -> None:
        self._selected = path
        self.update()

    # geometri
    def _geom(self):
        side = min(self.width(), self.height()) - 8
        cx, cy = self.width() / 2, self.height() / 2
        outer = side / 2
        hole = outer * 0.30
        ring_w = (outer - hole) / self.max_depth
        return cx, cy, hole, ring_w

    def _color(self, seg: dict, top_index: int) -> QColor:
        base = QColor(theme.CHART_COLORS[top_index % len(theme.CHART_COLORS)])
        d = seg["depth"]
        h, s, v, a = base.hsvHueF(), base.hsvSaturationF(), base.valueF(), 1.0
        v = max(0.18, v * (1.0 - 0.17 * (d - 1)))
        return QColor.fromHsvF(max(h, 0.0), s * (1.0 - 0.08 * (d - 1)), v, a)

    def _top_index(self, seg: dict) -> int:
        # Aynı üst-düzey atayı paylaşan bölümler aynı rengi alır
        tops = [s for s in self.segments if s["depth"] == 1]
        for i, t in enumerate(tops):
            if seg["start"] >= t["start"] - 1e-9 and seg["start"] < t["start"] + t["span"] - 1e-12:
                return i
        return 0

    def _path_for(self, seg: dict, cx, cy, hole, ring_w, inset: float = 0.0) -> QPainterPath:
        r_in = hole + (seg["depth"] - 1) * ring_w + 1.5 + inset
        r_out = hole + seg["depth"] * ring_w - 1.5 - inset
        a0 = 90 - seg["start"] * 360
        sweep = -seg["span"] * 360
        outer = QRectF(cx - r_out, cy - r_out, 2 * r_out, 2 * r_out)
        inner = QRectF(cx - r_in, cy - r_in, 2 * r_in, 2 * r_in)
        path = QPainterPath()
        path.arcMoveTo(outer, a0)
        path.arcTo(outer, a0, sweep)
        path.arcTo(inner, a0 + sweep, -sweep)
        path.closeSubpath()
        return path

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = theme.current()
        cx, cy, hole, ring_w = self._geom()
        # kılavuz halkalar (radar hissi)
        guide = QPen(QColor(pal["border"]), 1)
        p.setPen(guide)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for d in range(self.max_depth + 1):
            r = hole + d * ring_w
            p.drawEllipse(QPointF(cx, cy), r, r)
        for i, seg in enumerate(self.segments):
            col = self._color(seg, self._top_index(seg))
            if i == self._hover or seg["path"] == self._selected:
                col = col.lighter(125)
            p.setPen(QPen(QColor(pal["surface"]), 1.2))
            p.setBrush(col)
            p.drawPath(self._path_for(seg, cx, cy, hole, ring_w))
        # merkez metni
        p.setPen(QColor(pal["text"]))
        f = theme.mono_font(13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(cx - hole, cy - 18, 2 * hole, 22), Qt.AlignmentFlag.AlignCenter, self.center_title)
        p.setPen(QColor(pal["muted"]))
        p.setFont(theme.ui_font(8))
        p.drawText(QRectF(cx - hole, cy + 4, 2 * hole, 18), Qt.AlignmentFlag.AlignCenter, self.center_sub)
        if not self.segments:
            p.setPen(QColor(pal["faint"]))
            p.setFont(theme.ui_font(9))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "")

    def _hit(self, pos) -> int:
        cx, cy, hole, ring_w = self._geom()
        dx, dy = pos.x() - cx, pos.y() - cy
        r = math.hypot(dx, dy)
        if r < hole or r > hole + self.max_depth * ring_w:
            return -1
        depth = int((r - hole) / ring_w) + 1
        frac = (math.atan2(dx, -dy) / (2 * math.pi)) % 1.0
        for i, s in enumerate(self.segments):
            if s["depth"] == depth and s["start"] <= frac < s["start"] + s["span"]:
                return i
        return -1

    def mouseMoveEvent(self, e):
        i = self._hit(e.position())
        if i != self._hover:
            self._hover = i
            self.update()
        if i >= 0:
            s = self.segments[i]
            QToolTip.showText(e.globalPosition().toPoint(), f"{s['path']}\n{human_size(s['size'])}", self)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            QToolTip.hideText()
            self.unsetCursor()

    def leaveEvent(self, _):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        i = self._hit(e.position())
        if i >= 0:
            self._selected = self.segments[i]["path"]
            self.segmentClicked.emit(self._selected)
            self.update()


class TrendChart(QWidget):
    """Matplotlib ile zaman serisi grafiği (tema renklerine uyar)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        os.environ.setdefault("QT_API", "pyside6")
        import matplotlib
        matplotlib.use("QtAgg")
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        from matplotlib.figure import Figure

        self.figure = Figure(figsize=(5, 3), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot(111)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.canvas)
        self._series: list[tuple[str, list[tuple[float, float]]]] = []
        self._empty_msg = "Gösterilecek veri yok"
        self.redraw()

    def set_series(self, series: list[tuple[str, list[tuple[float, float]]]], empty_msg: str | None = None) -> None:
        self._series = series
        if empty_msg:
            self._empty_msg = empty_msg
        self.redraw()

    def redraw(self) -> None:
        import datetime as dt

        import matplotlib.dates as mdates
        from matplotlib.ticker import FuncFormatter

        pal = theme.current()
        fig, ax = self.figure, self.ax
        ax.clear()
        fig.patch.set_facecolor(pal["surface"])
        ax.set_facecolor(pal["surface"])
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(colors=pal["muted"], labelsize=8, length=0)
        ax.grid(True, color=pal["border"], linewidth=0.6, alpha=0.8)
        ax.set_axisbelow(True)
        has = any(pts for _, pts in self._series)
        if not has:
            ax.text(0.5, 0.5, self._empty_msg, ha="center", va="center", color=pal["faint"],
                    transform=ax.transAxes, fontsize=10)
            ax.set_xticks([]); ax.set_yticks([])
        else:
            for i, (label, pts) in enumerate(self._series):
                if not pts:
                    continue
                xs = [dt.datetime.fromtimestamp(t) for t, _ in pts]
                ys = [v for _, v in pts]
                col = theme.CHART_COLORS[i % len(theme.CHART_COLORS)] if i else pal["accent"]
                ax.plot(xs, ys, color=col, linewidth=2, marker="o", markersize=4, label=label)
                if i == 0:
                    ax.fill_between(xs, ys, min(ys + [0]), color=col, alpha=0.10)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: human_size(v, 0)))
            loc = mdates.AutoDateLocator(minticks=3, maxticks=6)
            ax.xaxis.set_major_locator(loc)
            ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
            ax.margins(x=0.06, y=0.2)
            ax.set_ylim(bottom=0)
            if len(self._series) > 1:
                leg = ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, fontsize=8, frameon=False)
                for txt in leg.get_texts():
                    txt.set_color(pal["muted"])
                    fig.subplots_adjust(left=0.13, right=0.97, top=0.88, bottom=0.14)
        self.canvas.draw_idle()
