"""Ortak iletişim kutuları."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout

from core import fileops
from core.formatting import human_size, human_time


class PropertiesDialog(QDialog):
    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        from .common import button, make_label

        self.setWindowTitle("Özellikler")
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(14)
        try:
            p = fileops.file_properties(path)
        except OSError as exc:
            lay.addWidget(make_label(f"Okunamadı: {exc}", "muted", wrap=True))
            p = None
        if p:
            lay.addWidget(make_label(p.name, "title"))
            form = QFormLayout()
            form.setHorizontalSpacing(24)
            form.setVerticalSpacing(8)

            def row(k, v, mono=False):
                val = QLabel(v)
                val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                val.setWordWrap(True)
                if mono:
                    val.setProperty("role", "mono")
                form.addRow(make_label(k, "muted"), val)

            row("Konum", os.path.dirname(p.path) or p.path)
            row("Tür", p.category + (f" ({p.extension})" if p.extension else ""))
            if not p.is_dir:
                row("Boyut", f"{human_size(p.size)}  ({p.size:,} bayt)".replace(",", "."), True)
            row("Oluşturulma", human_time(p.created), True)
            row("Değiştirilme", human_time(p.modified), True)
            row("Son erişim", human_time(p.accessed), True)
            flags = [n for n, on in (("Gizli", p.hidden), ("Salt okunur", p.readonly),
                                     ("Sistem tarafından korunuyor", p.protected)) if on]
            row("Öznitelikler", ", ".join(flags) or "—")
            lay.addLayout(form)
        row_btn = QHBoxLayout()
        row_btn.addStretch(1)
        close = button("Kapat", "primary")
        close.clicked.connect(self.accept)
        row_btn.addWidget(close)
        lay.addLayout(row_btn)
