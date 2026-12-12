from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QLineEdit, QMessageBox,
                               QScrollArea, QVBoxLayout, QWidget)

from pixelforge.ai.base import ConnectionStatus, TaskKind
from pixelforge.ai.manager import OLLAMA_ID
from pixelforge.core.app import AppContext
from pixelforge.core.errors import PixelForgeError
from pixelforge.ui.components import Card, PageHeader, StatusLabel, button, label, run_in_background

TASK_LABELS = {
    TaskKind.CHARACTER: "Character Studio", TaskKind.WORLD: "World Builder",
    TaskKind.STORY: "Story Forge", TaskKind.ENEMY: "Enemy Forge", TaskKind.ASSET: "Asset Forge",
}


class AIManagerPage(QWidget):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setObjectName("page")
        self._tasks: list = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 28)
        outer.setSpacing(20)
        outer.addWidget(PageHeader("AI Manager", "Connect local and cloud AI providers and route tasks to them."))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("page")
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 0, 8, 0)
        self.lay.setSpacing(16)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        self._build_ollama()
        self._build_cloud()
        self._build_routing()
        self.lay.addStretch()
        self.reload()

    # -- Ollama ----------------------------------------------------------
    def _build_ollama(self) -> None:
        card = Card("Ollama (local)")
        self.ollama_url = label("", "muted")
        card.body.addWidget(self.ollama_url)
        row = QHBoxLayout()
        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(240)
        self.model_combo.setPlaceholderText("Test connection to load models")
        row.addWidget(label("Default model"))
        row.addWidget(self.model_combo, 1)
        self.use_model_btn = button("Use This Model", self.save_model)
        row.addWidget(self.use_model_btn)
        card.body.addLayout(row)
        self.ollama_btn = button("Test Connection", self.test_ollama, "primary")
        card.body.addWidget(self.ollama_btn)
        self.ollama_status = StatusLabel("Not tested yet.")
        card.body.addWidget(self.ollama_status)
        self.lay.addWidget(card)

    def test_ollama(self) -> None:
        self.ollama_btn.setEnabled(False)
        self.ollama_status.show_status("Testing...", None)
        provider = self.ctx.ai.ollama()
        self._run(provider.test_connection, self._ollama_done,
                  lambda m: self._ollama_done(ConnectionStatus(False, m)))

    def _ollama_done(self, status: ConnectionStatus) -> None:
        self.ollama_btn.setEnabled(True)
        self.ollama_status.show_status(status.message, status.ok)
        if status.ok:
            saved = self.ctx.settings.get("ollama.model")
            self.model_combo.clear()
            self.model_combo.addItems(status.models)
            if saved in status.models:
                self.model_combo.setCurrentText(saved)

    def save_model(self) -> None:
        model = self.model_combo.currentText()
        if not model:
            QMessageBox.information(self, "No model", "Run 'Test Connection' first and pick an installed model.")
            return
        self.ctx.settings.set("ollama.model", model)
        self.ollama_status.show_status(f"Default Ollama model set to {model}.", True)

    # -- cloud -------------------------------------------------------------
    def _build_cloud(self) -> None:
        card = Card("Cloud providers (OpenAI-compatible)")
        card.body.addWidget(label("API keys are stored in the operating system's credential vault, "
                                  "never in the database or on disk in plain text.", "muted"))
        row = QHBoxLayout()
        self.cloud_combo = QComboBox()
        self.cloud_combo.currentIndexChanged.connect(self._load_cloud)
        row.addWidget(self.cloud_combo, 1)
        row.addWidget(button("New", self._new_cloud))
        self.cloud_delete = button("Delete", self.delete_cloud, "danger")
        row.addWidget(self.cloud_delete)
        card.body.addLayout(row)
        form = QFormLayout()
        self.c_name = QLineEdit()
        self.c_url = QLineEdit()
        self.c_url.setPlaceholderText("https://api.openai.com/v1")
        self.c_model = QLineEdit()
        self.c_key = QLineEdit()
        self.c_key.setEchoMode(QLineEdit.Password)
        form.addRow("Name", self.c_name)
        form.addRow("Base URL", self.c_url)
        form.addRow("Model", self.c_model)
        form.addRow("API key", self.c_key)
        card.body.addLayout(form)
        btns = QHBoxLayout()
        btns.addWidget(button("Save Provider", self.save_cloud, "primary"))
        self.cloud_test = button("Test Connection", self.test_cloud)
        btns.addWidget(self.cloud_test)
        btns.addStretch()
        card.body.addLayout(btns)
        self.cloud_status = StatusLabel()
        card.body.addWidget(self.cloud_status)
        self.lay.addWidget(card)

    def _reload_cloud(self, select_id: str | None = None) -> None:
        self.cloud_combo.blockSignals(True)
        self.cloud_combo.clear()
        self.cloud_combo.addItem("(new provider)", None)
        for cfg in self.ctx.ai.cloud_configs():
            self.cloud_combo.addItem(cfg.name, cfg.id)
        idx = self.cloud_combo.findData(select_id) if select_id else 0
        self.cloud_combo.setCurrentIndex(max(idx, 0))
        self.cloud_combo.blockSignals(False)
        self._load_cloud()

    def _current_cloud_id(self) -> str | None:
        return self.cloud_combo.currentData()

    def _new_cloud(self) -> None:
        self.cloud_combo.setCurrentIndex(0)

    def _load_cloud(self) -> None:
        pid = self._current_cloud_id()
        self.c_key.clear()
        self.cloud_delete.setEnabled(pid is not None)
        self.cloud_test.setEnabled(pid is not None)
        if pid is None:
            self.c_name.clear(); self.c_url.clear(); self.c_model.clear()
            self.c_key.setPlaceholderText("Required")
            return
        cfg = next(c for c in self.ctx.ai.cloud_configs() if c.id == pid)
        self.c_name.setText(cfg.name); self.c_url.setText(cfg.base_url); self.c_model.setText(cfg.model)
        self.c_key.setPlaceholderText("Saved - leave blank to keep" if self.ctx.ai.credentials.has(pid)
                                      else "No key saved")

    def save_cloud(self) -> None:
        try:
            cfg = self.ctx.ai.save_cloud(self.c_name.text(), self.c_url.text(), self.c_model.text(),
                                         self.c_key.text(), self._current_cloud_id())
        except PixelForgeError as exc:
            self.cloud_status.show_status(str(exc), False)
            return
        self._reload_cloud(cfg.id)
        self._reload_routing()
        self.cloud_status.show_status(f"Saved '{cfg.name}'.", True)

    def delete_cloud(self) -> None:
        pid = self._current_cloud_id()
        if pid is None:
            return
        if QMessageBox.question(self, "Delete provider",
                                f"Delete '{self.c_name.text()}' and its stored API key?") != QMessageBox.Yes:
            return
        try:
            self.ctx.ai.delete_cloud(pid)
        except PixelForgeError as exc:
            self.cloud_status.show_status(str(exc), False)
            return
        self._reload_cloud()
        self._reload_routing()
        self.cloud_status.show_status("Provider deleted.", True)

    def test_cloud(self) -> None:
        pid = self._current_cloud_id()
        if pid is None:
            return
        self.cloud_test.setEnabled(False)
        self.cloud_status.show_status("Testing...", None)

        def done(status: ConnectionStatus) -> None:
            self.cloud_test.setEnabled(True)
            self.cloud_status.show_status(status.message, status.ok)

        try:
            provider = self.ctx.ai.provider(pid)  # DB access stays on the UI thread
        except PixelForgeError as exc:
            done(ConnectionStatus(False, str(exc)))
            return
        self._run(provider.test_connection, done, lambda m: done(ConnectionStatus(False, m)))

    # -- routing -----------------------------------------------------------
    def _build_routing(self) -> None:
        card = Card("Task routing")
        card.body.addWidget(label("Choose which provider handles each kind of generation. "
                                  "The generators arrive in later milestones; routing is saved now.", "muted"))
        form = QFormLayout()
        self.default_combo = QComboBox()
        self.default_combo.activated.connect(self._save_default)
        form.addRow("Default provider", self.default_combo)
        self.route_combos: dict[TaskKind, QComboBox] = {}
        for task, name in TASK_LABELS.items():
            combo = QComboBox()
            combo.activated.connect(lambda _i, t=task, c=combo: self._save_route(t, c))
            self.route_combos[task] = combo
            form.addRow(name, combo)
        card.body.addLayout(form)
        self.route_status = StatusLabel()
        card.body.addWidget(self.route_status)
        self.lay.addWidget(card)

    def _reload_routing(self) -> None:
        choices = self.ctx.ai.all_provider_choices()
        default = self.ctx.settings.get("ai.default_provider")
        for combo, current in [(self.default_combo, default)] + [
                (c, self.ctx.settings.get(f"route.{t.value}") or default)
                for t, c in self.route_combos.items()]:
            combo.clear()
            for pid, name in choices:
                combo.addItem(name, pid)
            combo.setCurrentIndex(max(combo.findData(current), 0))

    def _save_default(self, _i: int) -> None:
        self.ctx.settings.set("ai.default_provider", self.default_combo.currentData())
        self.route_status.show_status("Default provider saved.", True)

    def _save_route(self, task: TaskKind, combo: QComboBox) -> None:
        try:
            self.ctx.ai.set_route(task, combo.currentData())
        except PixelForgeError as exc:
            self.route_status.show_status(str(exc), False)
            return
        self.route_status.show_status(f"{TASK_LABELS[task]} now uses {combo.currentText()}.", True)

    # -- shared ------------------------------------------------------------
    def reload(self) -> None:
        self.ollama_url.setText(f"Server: {self.ctx.settings.get('ollama.base_url')}  "
                                f"(change it in Settings)")
        self._reload_cloud(self._current_cloud_id())
        self._reload_routing()
        saved = self.ctx.settings.get("ollama.model")
        if saved and self.model_combo.findText(saved) < 0:
            self.model_combo.addItem(saved)
            self.model_combo.setCurrentText(saved)

    refresh = reload

    def _run(self, fn, on_done, on_failed) -> None:
        self._tasks.append(run_in_background(fn, on_done, on_failed))
