"""Disk Monitor."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
from PySide6.QtWidgets import QAbstractItemView, QHeaderView

from core.util import fmt_bytes, fmt_rate
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card
from .widgets.charts import HistoryChart


class DiskPage(BasePage):
    def __init__(self) -> None:
        super().__init__("Disk Monitor", "Bölüm kapasiteleri ve gerçek zamanlı okuma/yazma hızları.")
        top = QHBoxLayout(); top.setSpacing(14)
        self.rd = Card(); self.wr = Card()
        for c, t in ((self.rd, "OKUMA HIZI"), (self.wr, "YAZMA HIZI")):
            l = QLabel(t); l.setObjectName("muted"); c.lay.addWidget(l)
        self.rd_val = QLabel("—"); self.rd_val.setObjectName("big"); self.rd.lay.addWidget(self.rd_val)
        self.wr_val = QLabel("—"); self.wr_val.setObjectName("big"); self.wr.lay.addWidget(self.wr_val)
        top.addWidget(self.rd); top.addWidget(self.wr)
        self.add_layout(top)

        cc = Card("Okuma / yazma geçmişi")
        self.chart = self.track(HistoryChart((("Okuma", theme.ACCENT_HI), ("Yazma", theme.CYAN)), y_max=None,
                                              fmt=lambda v: fmt_rate(v), legend=True, fill=False))
        self.chart.setMinimumHeight(210); cc.lay.addWidget(self.chart)
        self.body.addWidget(cc)

        self.parts_card = Card("Bölümler")
        self.parts_lay = QVBoxLayout(); self.parts_lay.setSpacing(10)
        pw = QWidget(); pw.setLayout(self.parts_lay); self.parts_card.lay.addWidget(pw)
        self.body.addWidget(self.parts_card)
        self._sig: tuple = ()
        self._rows: dict[str, tuple[QLabel, QLabel, QProgressBar]] = {}

        dcard = Card("Fiziksel disk başına hız")
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Disk", "Okuma", "Yazma"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setMinimumHeight(140)
        dcard.lay.addWidget(self.table)
        self.body.addWidget(dcard); self.body.addStretch(1)

    def _rebuild(self, parts: list[dict]) -> None:
        while self.parts_lay.count():
            it = self.parts_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._rows.clear()
        for p in parts:
            box = QWidget(); v = QVBoxLayout(box); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
            head = QHBoxLayout()
            name = QLabel(f"{p['mount']}  ·  {p['fstype']}"); name.setObjectName("h2")
            info = QLabel(""); info.setObjectName("muted")
            head.addWidget(name); head.addStretch(1); head.addWidget(info)
            bar = QProgressBar(); bar.setRange(0, 1000); bar.setTextVisible(False)
            v.addLayout(head); v.addWidget(bar)
            self.parts_lay.addWidget(box)
            self._rows[p["device"]] = (name, info, bar)

    def on_sample(self, s: dict) -> None:
        if "disk" not in s:
            return
        d = s["disk"]
        self.chart.push([d["read_bps"], d["write_bps"]])
        if not self.isVisible():
            return
        self.rd_val.setText(fmt_rate(d["read_bps"])); self.wr_val.setText(fmt_rate(d["write_bps"]))
        sig = tuple(p["device"] for p in d["partitions"])
        if sig != self._sig:
            self._sig = sig; self._rebuild(d["partitions"])
        for p in d["partitions"]:
            row = self._rows.get(p["device"])
            if not row:
                continue
            _, info, bar = row
            info.setText(f"{fmt_bytes(p['used'])} kullanılan · {fmt_bytes(p['free'])} boş · toplam {fmt_bytes(p['total'])}"
                         f"  ({p['percent']:.0f}%)")
            bar.setValue(int(p["percent"] * 10))
            bar.setStyleSheet(f"QProgressBar::chunk {{ background: {theme.level_color(p['percent'], 80, 92)};"
                              " border-radius: 4px; }")
        items = sorted(d["per_disk"].items())
        self.table.setRowCount(len(items))
        for r, (name, v) in enumerate(items):
            for c, txt in enumerate((name, fmt_rate(v["read"]), fmt_rate(v["write"]))):
                it = self.table.item(r, c)
                if it is None:
                    it = QTableWidgetItem(); self.table.setItem(r, c, it)
                it.setText(txt)
