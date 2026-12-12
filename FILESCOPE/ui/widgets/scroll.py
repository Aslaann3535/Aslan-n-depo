from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QWidget


def scroll_page(content: QWidget) -> QScrollArea:
    """İçeriği dikey kaydırılabilir bir sayfaya sarar."""
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sa.setWidget(content)
    content.setObjectName("Page")
    sa.setStyleSheet("QScrollArea { background: transparent; }")
    return sa
