"""PULSE koyu teması: renk paleti ve Qt stil sayfası."""
from __future__ import annotations

BG = "#0a0c0f"
SURFACE = "#10141a"
CARD = "#141920"
CARD_HI = "#1a212b"
BORDER = "#222b36"
TEXT = "#e7ebf1"
MUTED = "#8793a4"
ACCENT = "#3b82f6"
ACCENT_HI = "#60a5fa"
ACCENT_DIM = "#1d3a6b"
OK = "#22c55e"
WARN = "#f59e0b"
BAD = "#ef4444"
CYAN = "#22d3ee"
VIOLET = "#a78bfa"

SERIES = [ACCENT_HI, CYAN, VIOLET, "#f472b6"]

FONT_FAMILY = "Segoe UI"


def level_color(pct: float | None, warn: float = 70, bad: float = 90) -> str:
    if pct is None:
        return MUTED
    return BAD if pct >= bad else WARN if pct >= warn else ACCENT


STYLESHEET = f"""
* {{ font-family: "{FONT_FAMILY}", "Segoe UI Variable", "Inter", "Noto Sans", sans-serif; font-size: 13px; }}
QMainWindow, QWidget#root {{ background: {BG}; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QLabel#h1 {{ font-size: 20px; font-weight: 600; }}
QLabel#h2 {{ font-size: 14px; font-weight: 600; color: {TEXT}; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#big {{ font-size: 30px; font-weight: 600; }}
QLabel#bigsm {{ font-size: 22px; font-weight: 600; }}
QLabel#note {{ color: {MUTED}; font-size: 12px; }}
QLabel#warn {{ color: {WARN}; font-size: 12px; }}

QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#topbar {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
QFrame#sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
QFrame#chip {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 12px; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT_DIM}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 4px; min-width: 30px; }}

QPushButton {{ background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 8px;
  padding: 7px 14px; color: {TEXT}; }}
QPushButton:hover {{ border-color: {ACCENT}; background: #1e2735; }}
QPushButton:pressed {{ background: {ACCENT_DIM}; }}
QPushButton:disabled {{ color: #4b5563; border-color: #1b222b; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HI}; }}
QPushButton#danger {{ background: #3a1518; border-color: #6b2227; color: #fca5a5; }}
QPushButton#danger:hover {{ background: #4a1a1e; border-color: {BAD}; }}

QLineEdit, QComboBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px;
  padding: 6px 10px; selection-background-color: {ACCENT}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER};
  selection-background-color: {ACCENT_DIM}; outline: none; }}

QTableView, QTableWidget {{ background: transparent; alternate-background-color: #11161d;
  gridline-color: transparent; border: none; selection-background-color: {ACCENT_DIM};
  selection-color: {TEXT}; outline: none; }}
QTableView::item {{ padding: 4px 8px; border: none; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {CARD}; color: {MUTED}; border: none;
  border-bottom: 1px solid {BORDER}; padding: 7px 8px; font-weight: 600; }}
QHeaderView::section:hover {{ color: {TEXT}; }}

QProgressBar {{ background: #1b222c; border: none; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}

QTextEdit, QPlainTextEdit, QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER};
  border-radius: 10px; padding: 8px; selection-background-color: {ACCENT}; }}
QListWidget::item {{ padding: 6px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {ACCENT_DIM}; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {BORDER};
  background: {SURFACE}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QToolTip {{ background: {CARD_HI}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 8px; }}
QMessageBox {{ background: {CARD}; }}
QDialog {{ background: {CARD}; }}
"""
