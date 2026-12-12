"""Dashboard: CPU, RAM, GPU, disk ve ağ özeti + birleşik canlı grafik."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QWidget

from core.util import fmt_bytes, fmt_pct, fmt_rate, fmt_temp
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card
from .widgets.charts import HistoryChart
from .widgets.tiles import MetricTile


class DashboardPage(BasePage):
    def __init__(self) -> None:
        super().__init__("Dashboard", "Sisteminizin anlık durumu — tüm değerler gerçek donanımdan okunur.")
        grid = QGridLayout()
        grid.setSpacing(14)
        self.cpu = MetricTile("cpu", "İŞLEMCİ")
        self.ram = MetricTile("ram", "BELLEK (RAM)")
        self.gpu = MetricTile("gpu", "EKRAN KARTI")
        self.disk = MetricTile("disk", "DİSK G/Ç", series=(("Okuma", theme.ACCENT_HI), ("Yazma", theme.CYAN)),
                               y_max=None)
        self.net = MetricTile("network", "AĞ", series=(("İndirme", theme.ACCENT_HI), ("Yükleme", theme.VIOLET)),
                              y_max=None)
        tiles = [self.cpu, self.ram, self.gpu, self.disk, self.net]
        for t in tiles:
            self.track(t.chart)
        for i, t in enumerate(tiles):
            grid.addWidget(t, i // 3, i % 3)
        self.sysinfo = Card("Sistem")
        self.sys_line = self.sysinfo.lay
        from PySide6.QtWidgets import QLabel
        self.sys_lbl = QLabel("Veri bekleniyor…")
        self.sys_lbl.setObjectName("muted"); self.sys_lbl.setWordWrap(True)
        self.sysinfo.lay.addWidget(self.sys_lbl)
        grid.addWidget(self.sysinfo, 1, 2)
        for c in range(3):
            grid.setColumnStretch(c, 1)
        self.add_layout(grid)

        big = Card("Canlı kullanım (%)")
        self.big = self.track(HistoryChart((("CPU", theme.ACCENT_HI), ("RAM", theme.VIOLET), ("GPU", theme.CYAN)),
                                           y_max=100, fmt=lambda v: f"{v:.0f}%", legend=True))
        self.big.setMinimumHeight(240)
        big.lay.addWidget(self.big)
        self.body.addWidget(big, 1)
        self._gpu_util = None
        self._cpu_model = ""
        self._cpu_temp = None

    def on_static(self, s: dict) -> None:
        if "cpu" in s.get("static", {}):
            self._cpu_model = s["static"]["cpu"]["model"]

    def on_sensors(self, s: dict) -> None:
        self._cpu_temp = s.get("cpu_temp")

    def on_gpu(self, g: dict) -> None:
        gpus = g.get("gpus", [])
        if not gpus:
            self._gpu_util = None
            self.gpu.set("Yok", g.get("notes", ["GPU verisi yok"])[0] if g.get("notes") else "GPU verisi yok",
                         theme.MUTED)
            self.gpu.chart.push(None)
            return
        x = gpus[0]
        self._gpu_util = x.get("util")
        extra = []
        if x.get("vram_used") is not None and x.get("vram_total"):
            extra.append(f"VRAM {fmt_bytes(x['vram_used'])} / {fmt_bytes(x['vram_total'])}")
        elif x.get("vram_used") is not None:
            extra.append(f"VRAM {fmt_bytes(x['vram_used'])}")
        if x.get("temp") is not None:
            extra.append(fmt_temp(x["temp"]))
        if self._gpu_util is None:
            self.gpu.set("Ölçülemiyor", x["name"] + " · kullanım sayacı yok", theme.MUTED)
        else:
            self.gpu.set(fmt_pct(self._gpu_util), x["name"] + ("\n" + " · ".join(extra) if extra else ""),
                         theme.level_color(self._gpu_util))
        self.gpu.chart.push(self._gpu_util)

    def on_sample(self, s: dict) -> None:
        if "cpu" not in s:
            return
        c, r, d, n = s["cpu"], s["ram"], s["disk"], s["net"]
        sub = self._cpu_model
        if self._cpu_temp is not None:
            sub += f" · {fmt_temp(self._cpu_temp)}"
        self.cpu.set(fmt_pct(c["percent"]), sub, theme.level_color(c["percent"]))
        self.cpu.chart.push(c["percent"])
        self.ram.set(fmt_pct(r["percent"]), f"{fmt_bytes(r['used'])} / {fmt_bytes(r['total'])}",
                     theme.level_color(r["percent"]))
        self.ram.chart.push(r["percent"])
        self.disk.set(fmt_rate(d["read_bps"] + d["write_bps"]),
                      f"Okuma {fmt_rate(d['read_bps'])} · Yazma {fmt_rate(d['write_bps'])}")
        self.disk.chart.push([d["read_bps"], d["write_bps"]])
        self.net.set("↓ " + fmt_rate(n["down_bps"]), f"↑ {fmt_rate(n['up_bps'])} · oturum ↓ {fmt_bytes(n['recv_session'])}")
        self.net.chart.push([n["down_bps"], n["up_bps"]])
        self.big.push([c["percent"], r["percent"], self._gpu_util])
        parts = [f"{len(d['partitions'])} bölüm", f"{c['process_count']} işlem"]
        self.sys_lbl.setText(" · ".join(parts))
