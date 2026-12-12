"""Network Monitor."""
from __future__ import annotations

from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
                               QTableWidgetItem, QWidget)

from core.util import fmt_bytes, fmt_rate
from .base_page import BasePage
from .widgets import theme
from .widgets.basic import Card, KeyValueGrid
from .widgets.charts import HistoryChart


class NetworkPage(BasePage):
    def __init__(self) -> None:
        super().__init__("Network Monitor", "Anlık indirme/yükleme hızı, toplam veri kullanımı ve ağ arayüzleri.")
        top = QHBoxLayout(); top.setSpacing(14)
        self.dn = Card(); self.up = Card()
        for c, t in ((self.dn, "↓ İNDİRME"), (self.up, "↑ YÜKLEME")):
            l = QLabel(t); l.setObjectName("muted"); c.lay.addWidget(l)
        self.dn_val = QLabel("—"); self.dn_val.setObjectName("big")
        self.up_val = QLabel("—"); self.up_val.setObjectName("big")
        self.dn.lay.addWidget(self.dn_val); self.up.lay.addWidget(self.up_val)
        tot = Card("Toplam veri")
        self.kv = KeyValueGrid([("rs", "İndirilen (bu oturum)"), ("ss", "Yüklenen (bu oturum)"),
                                ("rb", "İndirilen (açılıştan beri)"), ("sb", "Yüklenen (açılıştan beri)"),
                                ("peak_d", "En yüksek indirme (oturum)"), ("peak_u", "En yüksek yükleme (oturum)")])
        tot.lay.addWidget(self.kv)
        top.addWidget(self.dn); top.addWidget(self.up); top.addWidget(tot, 1)
        self.add_layout(top)

        cc = Card("Ağ hızı geçmişi")
        self.chart = self.track(HistoryChart((("İndirme", theme.ACCENT_HI), ("Yükleme", theme.VIOLET)), y_max=None,
                                              fmt=lambda v: fmt_rate(v), legend=True, fill=False))
        self.chart.setMinimumHeight(220); cc.lay.addWidget(self.chart)
        self.body.addWidget(cc)

        ic = Card("Ağ arayüzleri")
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Arayüz", "Durum", "IPv4", "Hız", "↓ Anlık", "↑ Anlık", "Toplam ↓ / ↑"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setMinimumHeight(200)
        ic.lay.addWidget(self.table)
        self.body.addWidget(ic); self.body.addStretch(1)
        self._peak_d = self._peak_u = 0.0

    def on_sample(self, s: dict) -> None:
        if "net" not in s:
            return
        n = s["net"]
        self._peak_d = max(self._peak_d, n["down_bps"]); self._peak_u = max(self._peak_u, n["up_bps"])
        self.chart.push([n["down_bps"], n["up_bps"]])
        if not self.isVisible():
            return
        self.dn_val.setText(fmt_rate(n["down_bps"])); self.up_val.setText(fmt_rate(n["up_bps"]))
        self.kv.set("rs", fmt_bytes(n["recv_session"])); self.kv.set("ss", fmt_bytes(n["sent_session"]))
        self.kv.set("rb", fmt_bytes(n["recv_total_boot"])); self.kv.set("sb", fmt_bytes(n["sent_total_boot"]))
        self.kv.set("peak_d", fmt_rate(self._peak_d)); self.kv.set("peak_u", fmt_rate(self._peak_u))
        ifs = sorted(n["interfaces"], key=lambda i: (not i["is_up"], -(i["down"] + i["up"]), i["name"]))
        self.table.setRowCount(len(ifs))
        for r, i in enumerate(ifs):
            vals = [i["name"], "Bağlı" if i["is_up"] else "Kapalı", i["ipv4"] or "—",
                    f"{i['speed_mbps']} Mb/s" if i["speed_mbps"] else "—", fmt_rate(i["down"]), fmt_rate(i["up"]),
                    f"{fmt_bytes(i['recv_total'])} / {fmt_bytes(i['sent_total'])}"]
            for c, t in enumerate(vals):
                it = self.table.item(r, c)
                if it is None:
                    it = QTableWidgetItem(); self.table.setItem(r, c, it)
                it.setText(t)
