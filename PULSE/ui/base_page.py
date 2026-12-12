"""Tüm sayfaların ortak tabanı: başlık, kaydırılabilir gövde, grafik aralığı yönetimi."""
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .widgets.basic import scrollable
from .widgets.charts import HistoryChart


class BasePage(QWidget):
    def __init__(self, title: str, subtitle: str = "", scroll: bool = True,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.page_title = title
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(24, 20, 24, 24)
        self.body.setSpacing(14)
        h = QLabel(title); h.setObjectName("h1")
        self.body.addWidget(h)
        if subtitle:
            s = QLabel(subtitle); s.setObjectName("muted"); s.setWordWrap(True)
            self.body.addWidget(s)
        outer.addWidget(scrollable(inner) if scroll else inner)
        self.charts: list[HistoryChart] = []

    def add_layout(self, layout, stretch: int = 0) -> QWidget:
        """Sayfa gövdesine kenar boşluksuz bir düzen ekler."""
        layout.setContentsMargins(0, 0, 0, 0)
        w = QWidget(); w.setLayout(layout)
        self.body.addWidget(w, stretch)
        return w

    def track(self, chart: HistoryChart) -> HistoryChart:
        self.charts.append(chart)
        return chart

    def set_interval(self, seconds: float) -> None:
        for c in self.charts:
            c.set_interval(seconds)

    # Alt sınıflar gereken yöntemleri geçersiz kılar
    def on_sample(self, s: dict) -> None: ...
    def on_static(self, s: dict) -> None: ...
    def on_gpu(self, g: dict) -> None: ...
    def on_sensors(self, s: dict) -> None: ...
    def on_processes(self, rows: list, meta: dict) -> None: ...
    def on_activated(self, active: bool) -> None: ...
