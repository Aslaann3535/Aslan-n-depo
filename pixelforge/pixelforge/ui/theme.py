from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

BG = "#14161a"
PANEL = "#1b1e24"
BORDER = "#2a2e37"
TEXT = "#e6e8ec"
MUTED = "#8b91a0"
ACCENT = "#6c8cff"
OK = "#4cc38a"
ERR = "#ef6b6b"

QSS = f"""
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; color: {TEXT}; }}
QMainWindow, QWidget#page, QDialog {{ background: {BG}; }}
QWidget#sidebar {{ background: {PANEL}; border-right: 1px solid {BORDER}; }}
QLabel#logo {{ font-size: 18px; font-weight: 700; padding: 18px 16px 14px 16px; }}
QPushButton#nav {{ text-align: left; padding: 10px 16px; border: none; border-radius: 0;
    background: transparent; color: {MUTED}; border-left: 3px solid transparent; }}
QPushButton#nav:hover {{ background: #22262e; color: {TEXT}; }}
QPushButton#nav:checked {{ background: #232838; color: {TEXT}; border-left: 3px solid {ACCENT}; }}
QLabel#h1 {{ font-size: 22px; font-weight: 600; }}
QLabel#sub, QLabel#muted {{ color: {MUTED}; }}
QLabel#h2 {{ font-size: 15px; font-weight: 600; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; }}
QLabel#stat {{ font-size: 26px; font-weight: 600; }}
QLineEdit, QTextEdit, QComboBox, QSpinBox {{ background: #101216; border: 1px solid {BORDER};
    border-radius: 6px; padding: 6px 8px; selection-background-color: {ACCENT}; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {PANEL}; selection-background-color: #2b3350; }}
QPushButton {{ background: #262a33; border: 1px solid {BORDER}; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover {{ background: #2e333e; }}
QPushButton:disabled {{ color: #5a606d; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: #0b0d12; font-weight: 600; }}
QPushButton#primary:hover {{ background: #839eff; }}
QPushButton#danger:hover {{ background: #4a2326; border-color: {ERR}; }}
QTableWidget {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px;
    gridline-color: transparent; selection-background-color: #2b3350; }}
QHeaderView::section {{ background: {PANEL}; color: {MUTED}; border: none;
    border-bottom: 1px solid {BORDER}; padding: 8px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #343945; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QTableWidget::item {{ padding: 6px 8px; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER}; }}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(QSS)
