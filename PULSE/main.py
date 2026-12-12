"""PULSE 1.0 — Professional Windows Hardware Monitoring Software.

Çalıştırma:  python main.py   (Thonny'de de doğrudan ▶ ile çalışır)
"""
import os
import sys

# Thonny / farklı çalışma dizinlerinde paketlerin bulunabilmesi için
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def _check_dependencies() -> None:
    missing = []
    for mod, pip in (("PySide6", "PySide6"), ("psutil", "psutil"), ("pyqtgraph", "pyqtgraph"), ("numpy", "numpy")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pip)
    if missing:
        msg = ("Eksik paketler: " + ", ".join(missing) +
               "\nKurulum:  pip install -r requirements.txt")
        print(msg, file=sys.stderr)
        try:  # Thonny'de konsol görünmeyebilir; tkinter ile de göster
            import tkinter
            from tkinter import messagebox
            r = tkinter.Tk(); r.withdraw()
            messagebox.showerror("PULSE", msg)
        except Exception:
            pass
        sys.exit(1)


def main() -> int:
    _check_dependencies()
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication

    from core.database import Database
    from core.logger import setup_logging
    from core.paths import data_dir, resource_path
    from ui.main_window import MainWindow
    from ui.widgets import theme

    log = setup_logging()
    if sys.platform == "win32":  # görev çubuğunda kendi simgesi
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PULSE.HardwareMonitor.1")
        except Exception:
            pass
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("PULSE")
    app.setStyle("Fusion")
    f = QFont(theme.FONT_FAMILY, 10)
    app.setFont(f)
    app.setStyleSheet(theme.STYLESHEET)
    ico = resource_path(os.path.join("assets", "icons", "pulse.ico"))
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))
    db = Database(os.path.join(data_dir(), "pulse.db"))
    win = MainWindow(db)
    win.show()
    app.aboutToQuit.connect(win.shutdown_threads)
    log.info("PULSE başlatıldı")
    code = app.exec()
    log.info("PULSE kapandı (kod %s)", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
