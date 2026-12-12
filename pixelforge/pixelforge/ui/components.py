from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from pixelforge.ui import theme

SPACING = 16


def label(text: str, name: str = "") -> QLabel:
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    return lab


def button(text: str, slot: Callable | None = None, kind: str = "") -> QPushButton:
    btn = QPushButton(text)
    if kind:
        btn.setObjectName(kind)
    if slot:
        btn.clicked.connect(slot)
    return btn


class Card(QFrame):
    def __init__(self, title: str = "") -> None:
        super().__init__()
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(SPACING, SPACING, SPACING, SPACING)
        self.body.setSpacing(10)
        if title:
            self.body.addWidget(label(title, "h2"))


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(label(title, "h1"))
        if subtitle:
            lay.addWidget(label(subtitle, "sub"))


class StatusLabel(QLabel):
    """Colored one-line status text."""

    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self.setWordWrap(True)
        self.setObjectName("muted")

    def show_status(self, message: str, ok: bool | None) -> None:
        color = theme.MUTED if ok is None else (theme.OK if ok else theme.ERR)
        self.setStyleSheet(f"color: {color};")
        self.setText(message)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Task(QRunnable):
    def __init__(self, fn: Callable[[], object]) -> None:
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as exc:  # surfaced to the UI, never swallowed
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.signals.done.emit(result)


def run_in_background(fn: Callable[[], object], on_done: Callable[[object], None],
                      on_failed: Callable[[str], None]) -> _Task:
    """Run fn off the UI thread; callbacks are invoked on the UI thread."""
    task = _Task(fn)
    task.setAutoDelete(False)
    task.signals.done.connect(on_done)
    task.signals.failed.connect(on_failed)
    QThreadPool.globalInstance().start(task)
    return task
