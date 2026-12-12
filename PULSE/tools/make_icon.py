"""assets/icons/pulse.ico ve pulse.png üretir (python tools/make_icon.py)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter
from ui.widgets.icons import draw_icon

app = QGuiApplication([])
out = os.path.join(ROOT, "assets", "icons")
os.makedirs(out, exist_ok=True)
img = QImage(256, 256, QImage.Format_ARGB32)
img.fill(Qt.transparent)
p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
g = QLinearGradient(0, 0, 256, 256); g.setColorAt(0, QColor("#0f1724")); g.setColorAt(1, QColor("#0a0c0f"))
p.setBrush(g); p.setPen(QColor("#3b82f6")); p.drawRoundedRect(QRectF(6, 6, 244, 244), 54, 54)
draw_icon(p, "pulse", QRectF(36, 36, 184, 184), QColor("#60a5fa"))
p.end()
img.save(os.path.join(out, "pulse.png"))
print("ico:", img.save(os.path.join(out, "pulse.ico"), "ICO"))
