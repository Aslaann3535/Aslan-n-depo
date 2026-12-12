"""GPU Monitor: NVIDIA (NVML) ve AMD/Intel (Windows sayaçları). Desteklenmeyen alanlar açıkça belirtilir."""
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from core.util import fmt_bytes, fmt_freq, fmt_pct, fmt_temp
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card, KeyValueGrid
from .widgets.charts import CircularGauge, HistoryChart

NA = "Desteklenmiyor"


class GpuPanel(Card):
    def __init__(self, page: BasePage) -> None:
        super().__init__()
        self.name = QLabel("GPU"); self.name.setObjectName("h1")
        self.sub = QLabel(""); self.sub.setObjectName("muted")
        self.lay.addWidget(self.name); self.lay.addWidget(self.sub)
        row = QHBoxLayout(); row.setSpacing(18)
        self.gauge = CircularGauge("GPU", size=150)
        row.addWidget(self.gauge)
        col = QVBoxLayout()
        self.vram_lbl = QLabel("VRAM"); self.vram_lbl.setObjectName("muted")
        self.vram_bar = QProgressBar(); self.vram_bar.setRange(0, 1000); self.vram_bar.setTextVisible(False)
        col.addWidget(self.vram_lbl); col.addWidget(self.vram_bar)
        self.kv = KeyValueGrid([("util", "Kullanım"), ("vram", "VRAM"), ("temp", "Sıcaklık"),
                                ("core", "Çekirdek frekansı"), ("mem", "Bellek frekansı"),
                                ("power", "Güç"), ("fan", "Fan"), ("src", "Veri kaynağı")])
        col.addWidget(self.kv)
        row.addLayout(col, 1)
        self.lay.addLayout(row)
        self.chart = page.track(HistoryChart((("Kullanım", theme.CYAN),), y_max=100, fmt=lambda v: f"{v:.0f}%"))
        self.chart.setMinimumHeight(170)
        self.lay.addWidget(self.chart)
        self.unsup = QLabel(""); self.unsup.setObjectName("warn"); self.unsup.setWordWrap(True)
        self.lay.addWidget(self.unsup)

    def update_from(self, g: dict) -> None:
        self.name.setText(g["name"])
        self.sub.setText(f"{g['vendor']} · sürücü {g['driver'] or 'bilinmiyor'}")
        u = g.get("util")
        self.chart.push(u)
        if u is None:
            self.gauge.set_target(None, "—")
        else:
            self.gauge.set_target(u, fmt_pct(u))
        self.kv.set("util", fmt_pct(u) if u is not None else NA)
        used, total = g.get("vram_used"), g.get("vram_total")
        if used is not None and total:
            self.vram_bar.setValue(int(1000 * used / total))
            self.vram_lbl.setText(f"VRAM  {fmt_bytes(used)} / {fmt_bytes(total)}")
            self.kv.set("vram", f"{fmt_bytes(used)} / {fmt_bytes(total)}  ({100 * used / total:.0f}%)")
        elif used is not None:
            self.vram_bar.setValue(0)
            self.vram_lbl.setText(f"VRAM kullanımı {fmt_bytes(used)} (toplam okunamadı)")
            self.kv.set("vram", f"{fmt_bytes(used)} / toplam okunamadı")
        else:
            self.vram_bar.setValue(0); self.vram_lbl.setText("VRAM: " + NA); self.kv.set("vram", NA)
        t = g.get("temp")
        self.kv.set("temp", fmt_temp(t) if t is not None else NA, theme.level_color(t, 75, 88) if t is not None else None)
        self.kv.set("core", fmt_freq(g["core_clock"]) if g.get("core_clock") is not None else NA)
        self.kv.set("mem", fmt_freq(g["mem_clock"]) if g.get("mem_clock") is not None else NA)
        self.kv.set("power", f"{g['power_w']:.0f} W" if g.get("power_w") is not None else NA)
        self.kv.set("fan", f"{g['fan_percent']:.0f}%" if g.get("fan_percent") is not None else NA)
        self.kv.set("src", g.get("source", "—"))
        self.unsup.setText("\n".join("• " + x for x in g.get("unsupported", [])))


class GpuPage(BasePage):
    def __init__(self) -> None:
        super().__init__("GPU Monitor",
                         "NVIDIA: NVML üzerinden tam veri. AMD/Intel: Windows GPU sayaçları (kullanım, VRAM); "
                         "sıcaklık/frekans yalnızca LibreHardwareMonitor çalışıyorsa.")
        self.panels: list[GpuPanel] = []
        self.holder = QVBoxLayout(); self.holder.setSpacing(14)
        self.add_layout(self.holder)
        self.msg = QLabel("GPU taranıyor…"); self.msg.setObjectName("muted"); self.msg.setWordWrap(True)
        self.body.addWidget(self.msg)
        self.body.addStretch(1)

    def on_gpu(self, data: dict) -> None:
        gpus = data.get("gpus", [])
        self.msg.setText("\n".join(data.get("notes", [])))
        self.msg.setVisible(bool(self.msg.text()))
        while len(self.panels) < len(gpus):
            p = GpuPanel(self); self.panels.append(p); self.holder.addWidget(p)
            p.chart.set_interval(max(1.0, self.charts[0].interval) if self.charts else 1.0)
        for p, g in zip(self.panels, gpus):
            p.update_from(g)
        for p in self.panels[len(gpus):]:
            p.hide()

    def set_interval(self, seconds: float) -> None:
        super().set_interval(max(1.0, seconds))  # GPU örneklemesi en az 1 sn
