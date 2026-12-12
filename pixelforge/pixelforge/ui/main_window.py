from __future__ import annotations

from PySide6.QtWidgets import (QHBoxLayout, QMainWindow, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget, QButtonGroup)

from pixelforge import __version__
from pixelforge.core.app import AppContext
from pixelforge.ui.components import label
from pixelforge.ui.pages.ai_manager import AIManagerPage
from pixelforge.ui.pages.dashboard import DashboardPage
from pixelforge.ui.pages.placeholder import PlannedPage
from pixelforge.ui.pages.settings import SettingsPage

PLANNED = {
    "Character Studio": "Generate characters, backstories and stat sheets.",
    "World Builder": "Design locations, regions and lore.",
    "Asset Forge": "Create and refine game assets.",
    "Story Forge": "Plot arcs, quests and dialogue.",
    "Enemy Forge": "Design enemies, behaviours and encounters.",
    "Asset Library": "Browse and organise project assets.",
    "Engine Export": "File-based export to Godot, Unity and Unreal Engine.",
}


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"PixelForge {__version__}")
        self.resize(1180, 740)
        self.setMinimumSize(900, 600)

        root = QWidget()
        self.setCentralWidget(root)
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 12)
        side.setSpacing(0)
        side.addWidget(label("PixelForge", "logo"))

        self.stack = QStackedWidget()
        self.nav_buttons: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        group.setExclusive(True)

        self.dashboard = DashboardPage(ctx)
        self.ai_page = AIManagerPage(ctx)
        self.settings_page = SettingsPage(ctx)
        self.settings_page.saved.connect(self.ai_page.reload)

        pages: list[tuple[str, QWidget]] = [
            ("Dashboard", self.dashboard),
            ("Character Studio", PlannedPage("Character Studio", PLANNED["Character Studio"])),
            ("World Builder", PlannedPage("World Builder", PLANNED["World Builder"])),
            ("Asset Forge", PlannedPage("Asset Forge", PLANNED["Asset Forge"])),
            ("Story Forge", PlannedPage("Story Forge", PLANNED["Story Forge"])),
            ("Enemy Forge", PlannedPage("Enemy Forge", PLANNED["Enemy Forge"])),
            ("Asset Library", PlannedPage("Asset Library", PLANNED["Asset Library"])),
            ("AI Manager", self.ai_page),
            ("Engine Export", PlannedPage("Engine Export", PLANNED["Engine Export"])),
            ("Settings", self.settings_page),
        ]
        for index, (name, page) in enumerate(pages):
            btn = QPushButton(name)
            btn.setObjectName("nav")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, i=index: self.go_to(i))
            group.addButton(btn)
            side.addWidget(btn)
            self.nav_buttons[name] = btn
            self.stack.addWidget(page)
        side.addStretch()
        side.addWidget(label(f"  v{__version__}", "muted"))

        row.addWidget(sidebar)
        row.addWidget(self.stack, 1)
        self.statusBar().showMessage("Ready")
        self.dashboard.status_message.connect(self.statusBar().showMessage)
        self.go_to(0)

    def go_to(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        name = list(self.nav_buttons)[index]
        self.nav_buttons[name].setChecked(True)
        page = self.stack.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()
