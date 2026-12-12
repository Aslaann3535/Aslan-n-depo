"""Geliştirme aracı: sayfaların ekran görüntülerini (offscreen) üretir."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
out = sys.argv[1]; scan_dir = sys.argv[2]; theme_name = sys.argv[3] if len(sys.argv) > 3 else "graphite"
home = tempfile.mkdtemp(); os.environ["FILESCOPE_HOME"] = home
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from config import Settings, database_path, ensure_dirs, settings_path
from core.database import Database
from ui import theme
from ui.context import AppContext
from ui.main_window import MainWindow
ensure_dirs()
app = QApplication([])
s = Settings(); s.theme = theme_name; s.default_scan_folder = scan_dir
theme.apply_theme(app, theme_name)
ctx = AppContext(s, Database(database_path()), settings_path())
w = MainWindow(ctx); w.resize(1360, 900); w.show()
def wait(ms):
    l = QEventLoop(); QTimer.singleShot(ms, l.quit); l.exec()
wait(600)
ctx.start_scan(scan_dir)
while ctx.tasks.busy: wait(100)
wait(900)
names = ["dashboard","analysis","duplicates","large","explorer","history","settings"]
for i, n in enumerate(names):
    w.go(i); wait(500)
    w.grab().save(f"{out}/{n}.png")
print("ok")
