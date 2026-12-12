"""Ortak arayüz bileşenleri."""
from __future__ import annotations

import os

from PySide6.QtCore import QFileInfo, Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from core.duplicate_finder import DupProgress
from core.file_scanner import ScanProgress
from core.formatting import human_duration, human_size
from core.system_info import DiskInfo, list_disks

from ..i18n import t


def make_label(text: str = "", role: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    return lb


def polish(w: QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)


def button(text: str, kind: str = "", icon=None, tooltip: str = "") -> QPushButton:
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    if icon is not None:
        b.setIcon(icon)
    if tooltip:
        b.setToolTip(tooltip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class Panel(QFrame):
    """Yuvarlatılmış yüzey. Başlık verilirse üstte küçük bir eyebrow başlığı çizer."""

    def __init__(self, title: str = "", parent=None, margins=(18, 16, 18, 16), spacing=10):
        super().__init__(parent)
        self.setObjectName("Panel")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(*margins)
        self.body.setSpacing(spacing)
        self.title_row = QHBoxLayout()
        self.title_label = None
        if title:
            self.title_label = make_label(title.upper(), "eyebrow")
            self.title_row.addWidget(self.title_label)
            self.title_row.addStretch(1)
            self.body.addLayout(self.title_row)

    def add_header_widget(self, w: QWidget) -> None:
        if self.title_label is None:
            self.title_row.addStretch(1)
        self.title_row.addWidget(w)
        if self.title_row.parent() is None:
            self.body.insertLayout(0, self.title_row)


class ElidedLabel(QLabel):
    def __init__(self, text: str = "", parent=None, mode=Qt.TextElideMode.ElideMiddle):
        super().__init__(parent)
        self._full = ""
        self._mode = mode
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802
        self._full = text
        self.setToolTip(text)
        self._elide()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def _elide(self) -> None:
        fm = QFontMetrics(self.font())
        super().setText(fm.elidedText(self._full, self._mode, max(10, self.width())))


class ChipGroup(QWidget):
    """Tek seçimli hap (chip) düğmeleri."""

    changed = Signal(int)

    def __init__(self, labels: list[str], parent=None, selected: int = 0):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[QPushButton] = []
        for i, text in enumerate(labels):
            b = button(text, "chip")
            b.setCheckable(True)
            self.group.addButton(b, i)
            self.buttons.append(b)
            lay.addWidget(b)
        lay.addStretch(1)
        if labels:
            self.buttons[selected].setChecked(True)
        self.group.idClicked.connect(self.changed.emit)

    @property
    def index(self) -> int:
        return self.group.checkedId()

    def set_index(self, i: int) -> None:
        self.buttons[i].setChecked(True)


class SourcePicker(QWidget):
    """Disk listesi + 'Klasör seç…' ile taranacak kaynağı belirler."""

    changed = Signal(str)
    BROWSE = "__browse__"

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.combo = QComboBox()
        self.combo.setMinimumWidth(300)
        self.combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        lay.addWidget(self.combo, 1)
        self._custom: list[str] = []
        self._last_index = 0
        self.refresh()
        self.combo.activated.connect(self._on_activated)

    def refresh(self, keep: str | None = None) -> None:
        keep = keep or self.path()
        self.combo.blockSignals(True)
        self.combo.clear()
        for d in list_disks():
            self.combo.addItem(f"{d.mountpoint}   ·   {human_size(d.free)} {t('Boş').lower()}", d.mountpoint)
        for c in self._custom:
            self.combo.addItem(c, c)
        self.combo.addItem(t("Klasör Seç…"), self.BROWSE)
        self.combo.blockSignals(False)
        if keep:
            self.set_path(keep, emit=False)
        elif self.combo.count() > 1:
            self.combo.setCurrentIndex(0)
        self._last_index = self.combo.currentIndex()

    def path(self) -> str:
        data = self.combo.currentData()
        return "" if data in (None, self.BROWSE) else str(data)

    def set_path(self, path: str, emit: bool = True) -> None:
        for i in range(self.combo.count()):
            if self.combo.itemData(i) == path:
                self.combo.setCurrentIndex(i)
                self._last_index = i
                if emit:
                    self.changed.emit(path)
                return
        self._custom.append(path)
        self.refresh(keep=None)
        self.set_path(path, emit)

    def _on_activated(self, idx: int) -> None:
        if self.combo.itemData(idx) == self.BROWSE:
            start = self.path() or os.path.expanduser("~")
            chosen = QFileDialog.getExistingDirectory(self, t("Klasör Seç…"), start)
            if chosen:
                self.set_path(os.path.normpath(chosen))
            else:
                self.combo.setCurrentIndex(self._last_index)
            return
        self._last_index = idx
        self.changed.emit(self.path())


class ProgressStrip(QWidget):
    """Tarama/analiz ilerleme şeridi: belirsiz çubuk + sayaçlar + şu anki klasör."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 0)
        self.stats = make_label("", "mono")
        self.current = ElidedLabel("")
        self.current.setProperty("role", "faint")
        lay.addWidget(self.bar)
        lay.addWidget(self.stats)
        lay.addWidget(self.current)
        self.setVisible(False)

    def start(self, text: str = "") -> None:
        self.bar.setRange(0, 0)
        self.stats.setText(text)
        self.current.setText("")
        self.setVisible(True)

    def update_scan(self, p: ScanProgress) -> None:
        err = f"   ·   {p.errors} atlandı" if p.errors else ""
        self.stats.setText(f"{p.files:,} dosya   ·   {p.dirs:,} klasör   ·   {human_size(p.bytes)}"
                           f"   ·   {human_duration(p.elapsed)}{err}".replace(",", "."))
        self.current.setText(p.current)

    def update_dup(self, p: DupProgress) -> None:
        names = {"walk": "Dosyalar boyuta göre gruplanıyor", "partial": "Ön karma (ilk 64 KB)",
                 "full": "SHA-256 ile içerik doğrulanıyor"}
        if p.stage == "walk" or p.total <= 0:
            self.bar.setRange(0, 0)
            self.stats.setText(f"{names.get(p.stage, p.stage)}   ·   {p.files_seen:,} dosya   ·   "
                               f"{human_duration(p.elapsed)}".replace(",", "."))
        else:
            self.bar.setRange(0, p.total)
            self.bar.setValue(min(p.done, p.total))
            self.stats.setText(f"{names.get(p.stage, p.stage)}   ·   {p.done:,}/{p.total:,}   ·   "
                               f"{human_duration(p.elapsed)}".replace(",", "."))
        self.current.setText(p.current)

    def stop(self) -> None:
        self.setVisible(False)


def empty_state(text: str, sub: str = "") -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    a = make_label(text, "h2")
    a.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(a)
    if sub:
        b = make_label(sub, "muted", wrap=True)
        b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(b)
    return w


def page_header(title: str, subtitle: str = "") -> tuple[QWidget, QHBoxLayout]:
    """Sayfa başlığı + sağ tarafta eylem alanı."""
    w = QWidget()
    row = QHBoxLayout(w)
    row.setContentsMargins(0, 0, 0, 0)
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(make_label(title, "title"))
    if subtitle:
        col.addWidget(make_label(subtitle, "muted"))
    row.addLayout(col)
    row.addStretch(1)
    actions = QHBoxLayout()
    actions.setSpacing(8)
    row.addLayout(actions)
    return w, actions
