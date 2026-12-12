"""Panoda kullanılan metrik kartı: başlık, büyük değer, alt metin ve mini grafik."""
from __future__ import annotations

from typing import Optional, Sequence

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from . import theme
from .basic import Card
from .charts import HistoryChart
from .icons import make_pixmap


class MetricTile(Card):
    def __init__(self, icon: str, title: str, series: Sequence[tuple[str, str]] = (("", theme.ACCENT_HI),),
                 y_max: Optional[float] = 100.0, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self.lay.setSpacing(4)
        head = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(make_pixmap(icon, theme.ACCENT_HI, 18))
        t = QLabel(title)
        t.setObjectName("muted")
        head.addWidget(ic); head.addWidget(t); head.addStretch(1)
        self.lay.addLayout(head)
        self.value = QLabel("—")
        self.value.setObjectName("big")
        self.sub = QLabel(" ")
        self.sub.setObjectName("note")
        self.sub.setWordWrap(True)
        self.lay.addWidget(self.value)
        self.lay.addWidget(self.sub)
        self.chart = HistoryChart(series, y_max=y_max, mini=True)
        self.chart.setMinimumHeight(52)
        self.chart.setMaximumHeight(70)
        self.lay.addWidget(self.chart)

    def set(self, value: str, sub: str = " ", color: Optional[str] = None) -> None:
        self.value.setText(value)
        self.value.setStyleSheet(f"color: {color};" if color else "")
        self.sub.setText(sub)
