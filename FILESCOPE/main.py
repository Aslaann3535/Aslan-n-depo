"""FILESCOPE — Windows dosya yönetimi ve disk analiz yazılımı (giriş noktası)."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_API", "pyside6")

# Kaynak klasörü içe aktarma yoluna ekle (python main.py ve PyInstaller için)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    from config import APP_NAME, APP_VERSION, Settings, database_path, ensure_dirs, settings_path
    from core.database import Database
    from core.logging_setup import setup_logging

    ensure_dirs()
    log_file = setup_logging()

    import logging

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from ui import i18n, theme
    from ui.context import AppContext
    from ui.main_window import MainWindow

    log = logging.getLogger("filescope")
    settings = Settings.load(settings_path())
    i18n.set_language(settings.language)
    log.info("%s %s başlatılıyor (log: %s)", APP_NAME, APP_VERSION, log_file)

    if sys.platform.startswith("win"):  # görev çubuğunda kendi simgesiyle görünsün
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Filescope.App")
        except Exception:  # noqa: BLE001
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    icon_path = os.path.join(base, "assets", "icons", "filescope.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    theme.apply_theme(app, settings.theme)

    db = Database(database_path())
    ctx = AppContext(settings, db, settings_path())
    win = MainWindow(ctx)
    win.show()
    code = app.exec()
    log.info("Uygulama kapandı (kod %s)", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
