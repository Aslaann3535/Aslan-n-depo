"""CPU Monitor."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QProgressBar, QWidget

from core.util import fmt_freq, fmt_pct, fmt_temp
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card, KeyValueGrid
from .widgets.charts import CircularGauge, HistoryChart


class CpuPage(BasePage):
    def __init__(self) -> None:
        super().__init__("CPU Monitor", "İşlemci modeli, kullanım, frekans ve çekirdek bilgileri.")
        top = QHBoxLayout(); top.setSpacing(14)
        gcard = Card("Toplam kullanım")
        self.gauge = CircularGauge("CPU", size=170)
        gcard.lay.addWidget(self.gauge)
        icard = Card("İşlemci")
        self.kv = KeyValueGrid([("model", "Model"), ("cores", "Fiziksel çekirdek"), ("threads", "Mantıksal işlemci"),
                                ("freq", "Anlık frekans"), ("fmax", "Azami frekans"), ("procs", "Çalışan işlem"),
                                ("osthreads", "Sistem iş parçacığı"), ("temp", "Sıcaklık")])
        icard.lay.addWidget(self.kv)
        self.temp_note = QLabel(""); self.temp_note.setObjectName("warn"); self.temp_note.setWordWrap(True)
        icard.lay.addWidget(self.temp_note)
        top.addWidget(gcard, 0); top.addWidget(icard, 1)
        self.add_layout(top)

        c1 = Card("Kullanım geçmişi")
        self.chart = self.track(HistoryChart((("CPU", theme.ACCENT_HI),), y_max=100, fmt=lambda v: f"{v:.0f}%"))
        self.chart.setMinimumHeight(190); c1.lay.addWidget(self.chart)
        c2 = Card("Frekans geçmişi")
        self.fchart = self.track(HistoryChart((("MHz", theme.CYAN),), y_max=None, fmt=lambda v: f"{v:.0f}"))
        self.fchart.setMinimumHeight(140); c2.lay.addWidget(self.fchart)
        self.body.addWidget(c1); self.body.addWidget(c2)

        self.cores_card = Card("Çekirdek başına kullanım")
        self.core_grid = QGridLayout(); self.core_grid.setHorizontalSpacing(18); self.core_grid.setVerticalSpacing(6)
        cw = QWidget(); cw.setLayout(self.core_grid); self.cores_card.lay.addWidget(cw)
        self.body.addWidget(self.cores_card)
        self.body.addStretch(1)
        self._bars: list[tuple[QProgressBar, QLabel]] = []
        self._temp_text_set = False

    def on_static(self, s: dict) -> None:
        i = s.get("static", {}).get("cpu")
        if i:
            self.kv.set("model", i["model"]); self.kv.set("cores", str(i["physical"] or "—"))
            self.kv.set("threads", str(i["logical"] or "—"))

    def on_sensors(self, s: dict) -> None:
        t = s.get("cpu_temp")
        if t is not None:
            self.kv.set("temp", f"{fmt_temp(t)}  ({s.get('source')})", theme.level_color(t, 75, 90))
            self.temp_note.setText("")
        else:
            self.kv.set("temp", "Desteklenmiyor / okunamadı", theme.MUTED)
            self.temp_note.setText(" ".join(s.get("notes", [])))

    def on_processes(self, rows: list, meta: dict) -> None:
        self.kv.set("osthreads", str(meta.get("thread_count", "—")))

    def on_sample(self, s: dict) -> None:
        if "cpu" not in s:
            return
        c = s["cpu"]
        self.chart.push(c["percent"]); self.fchart.push(c["freq_mhz"])
        if not self.isVisible():
            return
        self.gauge.set_target(c["percent"], fmt_pct(c["percent"]))
        self.kv.set("freq", fmt_freq(c["freq_mhz"]) if c["freq_mhz"] else "Okunamadı")
        self.kv.set("fmax", fmt_freq(c["freq_max_mhz"]) if c["freq_max_mhz"] else "Okunamadı")
        self.kv.set("procs", str(c["process_count"]))
        per = c["per_core"]
        if len(per) != len(self._bars):
            for b, l in self._bars:
                b.deleteLater(); l.deleteLater()
            self._bars.clear()
            cols = 2 if len(per) > 8 else 1
            for i in range(len(per)):
                name = QLabel(f"Çekirdek {i}"); name.setObjectName("muted")
                bar = QProgressBar(); bar.setRange(0, 100); bar.setTextVisible(False); bar.setFixedHeight(8)
                val = QLabel("0%"); val.setMinimumWidth(40)
                r, col = divmod(i, cols)
                self.core_grid.addWidget(name, r, col * 3)
                self.core_grid.addWidget(bar, r, col * 3 + 1)
                self.core_grid.addWidget(val, r, col * 3 + 2)
                self._bars.append((bar, val))
        for (bar, val), v in zip(self._bars, per):
            bar.setValue(int(v)); val.setText(f"{v:.0f}%")
            bar.setStyleSheet(f"QProgressBar::chunk {{ background: {theme.level_color(v)}; border-radius: 4px; }}")
