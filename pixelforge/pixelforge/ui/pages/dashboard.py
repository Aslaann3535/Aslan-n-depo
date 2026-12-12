from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QLineEdit, QMessageBox, QTableWidget,
                               QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget)

from pixelforge.core.app import AppContext
from pixelforge.core.errors import PixelForgeError
from pixelforge.database.repositories import ENGINES
from pixelforge.ui.components import Card, PageHeader, button, label, run_in_background


class NewProjectDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New Project")
        self.setMinimumWidth(420)
        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("My Game")
        self.engine = QComboBox()
        self.engine.addItems(ENGINES)
        self.description = QTextEdit()
        self.description.setFixedHeight(90)
        form.addRow("Name", self.name)
        form.addRow("Target engine", self.engine)
        form.addRow("Description", self.description)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Create")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.buttons)

    def values(self) -> tuple[str, str, str]:
        return self.name.text(), self.description.toPlainText(), self.engine.currentText()


class DashboardPage(QWidget):
    status_message = Signal(str)

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setObjectName("page")
        self._task = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(20)
        lay.addWidget(PageHeader("Dashboard", "Your projects and AI status at a glance."))

        stats = QHBoxLayout()
        stats.setSpacing(16)
        c1 = Card("Projects")
        self.project_count = label("0", "stat")
        c1.body.addWidget(self.project_count)
        c2 = Card("Local AI (Ollama)")
        self.ai_status = label("Checking...", "muted")
        self.ai_status.setWordWrap(True)
        c2.body.addWidget(self.ai_status)
        c2.body.addWidget(button("Re-check", self.check_ai))
        c1.setMinimumWidth(180)
        stats.addWidget(c1)
        stats.addWidget(c2, 2)
        lay.addLayout(stats)

        head = QHBoxLayout()
        head.addWidget(label("Projects", "h2"))
        head.addStretch()
        self.open_btn = button("Open Folder", self.open_folder)
        self.delete_btn = button("Remove", self.delete_project, "danger")
        head.addWidget(self.open_btn)
        head.addWidget(self.delete_btn)
        head.addWidget(button("New Project", self.new_project, "primary"))
        lay.addLayout(head)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Name", "Engine", "Created", "Description"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setColumnWidth(0, 240)
        self.table.setColumnWidth(1, 130)
        self.table.setColumnWidth(2, 110)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        lay.addWidget(self.table, 1)
        self.empty = label("No projects yet. Click 'New Project' to create your first one.", "muted")
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty)
        self.refresh()

    # -- data ------------------------------------------------------------
    def refresh(self) -> None:
        projects = self.ctx.projects.list()
        self.project_count.setText(str(len(projects)))
        self.table.setRowCount(len(projects))
        for row, p in enumerate(projects):
            for col, text in enumerate((p.name, p.engine, p.created_at[:10], p.description)):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setData(Qt.UserRole, p.id)
                self.table.setItem(row, col, item)
        self.table.setVisible(bool(projects))
        self.empty.setVisible(not projects)
        self._update_buttons()
        self.check_ai()

    def _selected_id(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.table.item(rows[0].row(), 0).data(Qt.UserRole)

    def _update_buttons(self) -> None:
        has = self._selected_id() is not None
        self.open_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)

    # -- actions ---------------------------------------------------------
    def new_project(self) -> None:
        dlg = NewProjectDialog(self)
        while dlg.exec() == QDialog.Accepted:
            name, desc, engine = dlg.values()
            try:
                project = self.ctx.projects.create(name, desc, engine)
            except PixelForgeError as exc:
                QMessageBox.warning(self, "Cannot create project", str(exc))
                continue
            self.status_message.emit(f"Created project '{project.name}'.")
            self.refresh()
            return

    def open_folder(self) -> None:
        pid = self._selected_id()
        if pid is None:
            return
        folder = Path(self.ctx.projects.get(pid).folder)
        if not folder.exists():
            QMessageBox.warning(self, "Folder missing", f"The folder no longer exists:\n{folder}")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            QMessageBox.warning(self, "Cannot open folder", f"Could not open:\n{folder}")

    def delete_project(self) -> None:
        pid = self._selected_id()
        if pid is None:
            return
        p = self.ctx.projects.get(pid)
        answer = QMessageBox.question(
            self, "Remove project",
            f"Remove '{p.name}' from PixelForge?\n\nFiles in {p.folder} are NOT deleted.")
        if answer == QMessageBox.Yes:
            self.ctx.projects.delete(pid)
            self.status_message.emit(f"Removed project '{p.name}'.")
            self.refresh()

    def check_ai(self) -> None:
        self.ai_status.setStyleSheet("")
        self.ai_status.setText("Checking...")
        provider = self.ctx.ai.ollama()

        def done(status) -> None:
            color = "#4cc38a" if status.ok else "#ef6b6b"
            self.ai_status.setStyleSheet(f"color: {color};")
            self.ai_status.setText(status.message)

        self._task = run_in_background(provider.test_connection, done,
                                       lambda msg: self.ai_status.setText(f"Check failed: {msg}"))
