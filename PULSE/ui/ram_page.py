"""RAM Monitor."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QWidget

from core.util import fmt_bytes, fmt_pct
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card, KeyValueGrid
from .widgets.charts import CircularGauge, HistoryChart


class RamPage(BasePage):
    def __init__(self) -> None:
        super().__init__("RAM Monitor", "Toplam, kullanılan ve boş bellek; sayfa dosyası ve geçmiş grafikleri.")
        top = QHBoxLayout(); top.setSpacing(14)
        g = Card("Kullanım")
        self.gauge = CircularGauge("RAM", size=170); g.lay.addWidget(self.gauge)
        k = Card("Bellek")
        self.kv = KeyValueGrid([("total", "Toplam RAM"), ("used", "Kullanılan"), ("avail", "Kullanılabilir"),
                                ("free", "Tamamen boş"), ("pct", "Kullanım yüzdesi"),
                                ("swap", "Sayfa dosyası / swap")])
        k.lay.addWidget(self.kv)
        top.addWidget(g); top.addWidget(k, 1)
        self.add_layout(top)
        c1 = Card("Kullanım yüzdesi geçmişi")
        self.chart = self.track(HistoryChart((("RAM", theme.VIOLET),), y_max=100, fmt=lambda v: f"{v:.0f}%"))
        self.chart.setMinimumHeight(200); c1.lay.addWidget(self.chart)
        c2 = Card("Kullanılan bellek (GB)")
        self.gchart = self.track(HistoryChart((("GB", theme.ACCENT_HI),), y_max=None, fmt=lambda v: f"{v:.1f}"))
        self.gchart.setMinimumHeight(160); c2.lay.addWidget(self.gchart)
        self.body.addWidget(c1); self.body.addWidget(c2); self.body.addStretch(1)

    def on_sample(self, s: dict) -> None:
        if "ram" not in s:
            return
        r = s["ram"]
        self.chart.push(r["percent"]); self.gchart.push(r["used"] / 2**30)
        if not self.isVisible():
            return
        self.gauge.set_target(r["percent"], fmt_pct(r["percent"]))
        self.kv.set("total", fmt_bytes(r["total"])); self.kv.set("used", fmt_bytes(r["used"]))
        self.kv.set("avail", fmt_bytes(r["available"])); self.kv.set("free", fmt_bytes(r["free"]))
        self.kv.set("pct", fmt_pct(r["percent"], 1), theme.level_color(r["percent"]))
        self.kv.set("swap", f"{fmt_bytes(r['swap_used'])} / {fmt_bytes(r['swap_total'])}" if r["swap_total"]
                    else "Yok")
