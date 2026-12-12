from __future__ import annotations

import sys
from dataclasses import dataclass

from pixelforge.ai.credentials import CredentialStore
from pixelforge.ai.manager import AIManager
from pixelforge.core import paths
from pixelforge.core.settings import Settings
from pixelforge.database.db import Database
from pixelforge.database.repositories import ProjectRepository


@dataclass
class AppContext:
    db: Database
    settings: Settings
    projects: ProjectRepository
    ai: AIManager

    @classmethod
    def create(cls, db_path=None, credentials: CredentialStore | None = None) -> "AppContext":
        db = Database(db_path or paths.database_path())
        settings = Settings(db)
        projects_root = paths.data_dir() / "projects"
        projects_root.mkdir(parents=True, exist_ok=True)
        return cls(db, settings, ProjectRepository(db, projects_root),
                   AIManager(db, settings, credentials or CredentialStore()))


def run() -> int:
    from PySide6.QtWidgets import QApplication

    from pixelforge.ui.main_window import MainWindow
    from pixelforge.ui.theme import apply_theme

    app = QApplication(sys.argv)
    app.setApplicationName("PixelForge")
    apply_theme(app)
    ctx = AppContext.create()
    window = MainWindow(ctx)
    window.show()
    code = app.exec()
    ctx.db.close()
    return code
