"""Tema paleti ve QSS üretimi. Koyu gri/siyah zemin + tek vurgu rengi (mavi)."""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

PALETTES: dict[str, dict] = {
    "graphite": dict(
        label="Grafit", dark=True,
        bg="#0F1114", rail="#0B0C0F", surface="#16191E", surface2="#1D2127", border="#2A2F37",
        text="#E7E9ED", muted="#8A92A0", faint="#5B6270",
        accent="#3B82F6", accent_hover="#5A9BFF", accent_dim="#173463", danger="#E5534B"),
    "black": dict(
        label="Siyah", dark=True,
        bg="#000000", rail="#000000", surface="#0B0C0E", surface2="#14161A", border="#23262C",
        text="#EDEEF0", muted="#8A8F99", faint="#555A64",
        accent="#3B82F6", accent_hover="#5A9BFF", accent_dim="#14315E", danger="#E5534B"),
    "light": dict(
        label="Açık", dark=False,
        bg="#F1F3F6", rail="#E4E7EC", surface="#FFFFFF", surface2="#F4F6F9", border="#D5DAE2",
        text="#14171C", muted="#5E6675", faint="#98A0AD",
        accent="#2563EB", accent_hover="#1D4FD0", accent_dim="#D6E4FF", danger="#D1362F"),
}

# Grafik renkleri: tek mavi ailesi + nötr gri tonları (gereksiz renk yok).
CHART_COLORS = ["#3B82F6", "#6FA8FF", "#2563EB", "#9CC2FF", "#1D4ED8", "#7E8BA3", "#546075", "#38404E"]

_current = "graphite"


def current() -> dict:
    return PALETTES[_current]


def current_name() -> str:
    return _current


def theme_choices() -> list[tuple[str, str]]:
    return [(k, v["label"]) for k, v in PALETTES.items()]


def color(key: str) -> QColor:
    return QColor(current()[key])


def mono_font(size: int = 10) -> QFont:
    f = QFont("Consolas")
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setPointSize(size)
    return f


def ui_font(size: int = 10) -> QFont:
    f = QFont("Segoe UI")
    f.setStyleHint(QFont.StyleHint.SansSerif)
    f.setPointSize(size)
    return f


def apply_theme(app: QApplication, name: str) -> None:
    global _current
    _current = name if name in PALETTES else "graphite"
    p = current()
    app.setStyle("Fusion")
    app.setFont(ui_font(10))
    pal = QPalette()
    c = QColor
    pal.setColor(QPalette.ColorRole.Window, c(p["bg"]))
    pal.setColor(QPalette.ColorRole.WindowText, c(p["text"]))
    pal.setColor(QPalette.ColorRole.Base, c(p["surface"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, c(p["surface2"]))
    pal.setColor(QPalette.ColorRole.Text, c(p["text"]))
    pal.setColor(QPalette.ColorRole.Button, c(p["surface2"]))
    pal.setColor(QPalette.ColorRole.ButtonText, c(p["text"]))
    pal.setColor(QPalette.ColorRole.Highlight, c(p["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, c("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, c(p["surface2"]))
    pal.setColor(QPalette.ColorRole.ToolTipText, c(p["text"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, c(p["faint"]))
    pal.setColor(QPalette.ColorRole.Link, c(p["accent_hover"]))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, c(p["faint"]))
    app.setPalette(pal)
    app.setStyleSheet(build_qss(p))


def build_qss(p: dict) -> str:
    return f"""
* {{ outline: none; }}
QMainWindow, QDialog {{ background: {p['bg']}; }}
QWidget#Page {{ background: {p['bg']}; }}
QLabel {{ color: {p['text']}; background: transparent; }}
QLabel[role="muted"] {{ color: {p['muted']}; }}
QLabel[role="faint"] {{ color: {p['faint']}; }}
QLabel[role="title"] {{ font-size: 22px; font-weight: 600; letter-spacing: 0.3px; }}
QLabel[role="h2"] {{ font-size: 13px; font-weight: 600; color: {p['text']}; }}
QLabel[role="eyebrow"] {{ font-size: 10px; font-weight: 600; color: {p['faint']}; letter-spacing: 1.6px; }}
QLabel[role="mono"] {{ font-family: Consolas, 'Cascadia Mono', monospace; }}

QFrame#Panel {{ background: {p['surface']}; border: 1px solid {p['border']}; border-radius: 14px; }}
QFrame#Rail {{ background: {p['rail']}; border-right: 1px solid {p['border']}; }}
QFrame#Hairline {{ background: {p['border']}; max-height: 1px; min-height: 1px; border: none; }}

QPushButton {{ background: {p['surface2']}; color: {p['text']}; border: 1px solid {p['border']};
    border-radius: 9px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {p['accent']}; }}
QPushButton:pressed {{ background: {p['accent_dim']}; }}
QPushButton:disabled {{ color: {p['faint']}; background: {p['surface']}; border-color: {p['border']}; }}
QPushButton[kind="primary"] {{ background: {p['accent']}; border-color: {p['accent']}; color: #FFFFFF; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; }}
QPushButton[kind="primary"]:disabled {{ background: {p['accent_dim']}; border-color: {p['accent_dim']}; color: {p['faint']}; }}
QPushButton[kind="danger"] {{ color: {p['danger']}; }}
QPushButton[kind="danger"]:hover {{ border-color: {p['danger']}; }}
QPushButton[kind="ghost"] {{ background: transparent; border-color: transparent; color: {p['muted']}; }}
QPushButton[kind="ghost"]:hover {{ color: {p['text']}; border-color: {p['border']}; }}
QPushButton[kind="chip"] {{ background: transparent; border: 1px solid {p['border']}; border-radius: 14px;
    padding: 5px 14px; color: {p['muted']}; }}
QPushButton[kind="chip"]:hover {{ color: {p['text']}; border-color: {p['faint']}; }}
QPushButton[kind="chip"]:checked {{ background: {p['accent_dim']}; border-color: {p['accent']}; color: {p['text']}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {p['surface2']}; color: {p['text']};
    border: 1px solid {p['border']}; border-radius: 9px; padding: 6px 10px; selection-background-color: {p['accent']}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {p['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
QComboBox QAbstractItemView {{ background: {p['surface2']}; border: 1px solid {p['border']};
    selection-background-color: {p['accent_dim']}; selection-color: {p['text']}; outline: none; }}

QTableView, QTreeView, QTreeWidget, QListWidget, QListView {{ background: {p['surface']}; color: {p['text']};
    border: none; gridline-color: transparent; selection-background-color: {p['accent_dim']};
    selection-color: {p['text']}; alternate-background-color: {p['surface']}; }}
QListWidget {{ background: {p['surface2']}; border: 1px solid {p['border']}; border-radius: 10px; padding: 4px; }}
QTableView::item, QTreeView::item, QListWidget::item {{ padding: 4px 6px; border: none; }}
QTableView::item:hover, QTreeView::item:hover, QListWidget::item:hover {{ background: {p['surface2']}; }}
QTableView::item:selected, QTreeView::item:selected, QListWidget::item:selected {{ background: {p['accent_dim']}; }}
QHeaderView {{ background: {p['surface']}; }}
QHeaderView::section {{ background: {p['surface']}; color: {p['muted']}; border: none;
    border-bottom: 1px solid {p['border']}; padding: 8px 8px; font-size: 11px; font-weight: 600; }}
QHeaderView::section {{ text-align: left; }}
QTableCornerButton::section {{ background: {p['surface']}; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['faint']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p['border']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {p['faint']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QProgressBar {{ background: {p['surface2']}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {p['accent']}; border-radius: 3px; }}

QSplitter::handle {{ background: transparent; }}
QToolTip {{ background: {p['surface2']}; color: {p['text']}; border: 1px solid {p['border']}; padding: 5px 8px; }}
QMenu {{ background: {p['surface2']}; color: {p['text']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 5px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 5px; }}
QMenu::item:selected {{ background: {p['accent_dim']}; }}
QMenu::separator {{ height: 1px; background: {p['border']}; margin: 4px 8px; }}
QStatusBar {{ background: {p['rail']}; color: {p['muted']}; border-top: 1px solid {p['border']}; }}
QStatusBar::item {{ border: none; }}
QTabWidget::pane {{ border: none; }}
QCheckBox, QRadioButton {{ color: {p['text']}; spacing: 8px; }}
QGroupBox {{ border: none; }}
"""
