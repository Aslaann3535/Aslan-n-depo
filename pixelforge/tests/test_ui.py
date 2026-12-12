import pytest
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from pixelforge.ui.main_window import MainWindow
from pixelforge.ui.pages import dashboard as dash_mod
from pixelforge.ui.theme import apply_theme


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def wait_for(qapp, cond, timeout=5000):
    import time
    end = time.time() + timeout / 1000
    while time.time() < end:
        QCoreApplication.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_navigation_has_all_pages(qapp, ctx):
    w = MainWindow(ctx)
    assert list(w.nav_buttons) == ["Dashboard", "Character Studio", "World Builder", "Asset Forge",
                                   "Story Forge", "Enemy Forge", "Asset Library", "AI Manager",
                                   "Engine Export", "Settings"]
    for i in range(10):
        w.nav_buttons[list(w.nav_buttons)[i]].click()
        assert w.stack.currentIndex() == i


def test_create_list_remove_project(qapp, ctx, monkeypatch):
    w = MainWindow(ctx)
    page = w.dashboard
    monkeypatch.setattr(dash_mod.NewProjectDialog, "exec", lambda self: QDialog.Accepted)
    monkeypatch.setattr(dash_mod.NewProjectDialog, "values", lambda self: ("Ghost Ship", "spooky", "Godot"))
    page.new_project()
    assert page.table.rowCount() == 1 and page.table.item(0, 0).text() == "Ghost Ship"
    assert page.project_count.text() == "1"
    # reopen app context: still listed
    assert ctx.projects.list()[0].name == "Ghost Ship"
    page.table.selectRow(0)
    assert page.delete_btn.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    page.delete_project()
    assert page.table.rowCount() == 0 and not page.table.isVisibleTo(page)


def test_duplicate_project_shows_warning(qapp, ctx, monkeypatch):
    w = MainWindow(ctx)
    ctx.projects.create("Dup")
    calls = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: calls.append(a[2]))
    results = iter([QDialog.Accepted, QDialog.Rejected])
    monkeypatch.setattr(dash_mod.NewProjectDialog, "exec", lambda self: next(results))
    monkeypatch.setattr(dash_mod.NewProjectDialog, "values", lambda self: ("dup", "", "Godot"))
    w.dashboard.new_project()
    assert calls and "already exists" in calls[0]


def test_settings_save_persists(qapp, ctx, monkeypatch):
    w = MainWindow(ctx)
    s = w.settings_page
    s.url.setText("http://example.test:9999/")
    s.timeout.setValue(12)
    s.save()
    assert ctx.settings.get("ollama.base_url") == "http://example.test:9999"
    assert ctx.settings.get_int("ai.timeout_seconds") == 12
    assert "http://example.test:9999" in w.ai_page.ollama_url.text()
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(1))
    s.url.setText("nonsense")
    s.save()
    assert warned and ctx.settings.get("ollama.base_url") == "http://example.test:9999"


def test_ollama_test_button(qapp, ctx, fake_server):
    url, _ = fake_server
    ctx.settings.set("ollama.base_url", url)
    w = MainWindow(ctx)
    p = w.ai_page
    p.ollama_btn.click()
    assert wait_for(qapp, lambda: p.model_combo.count() == 2)
    assert "Connected" in p.ollama_status.text()
    p.model_combo.setCurrentText("mistral:7b")
    p.use_model_btn.click()
    assert ctx.settings.get("ollama.model") == "mistral:7b"


def test_ollama_button_reports_failure(qapp, ctx):
    ctx.settings.set("ollama.base_url", "http://127.0.0.1:1")
    w = MainWindow(ctx)
    p = w.ai_page
    p.ollama_btn.click()
    assert wait_for(qapp, lambda: p.ollama_btn.isEnabled() and "Cannot reach" in p.ollama_status.text())


def test_cloud_provider_ui_flow(qapp, ctx, fake_server):
    url, _ = fake_server
    w = MainWindow(ctx)
    p = w.ai_page
    p.c_name.setText("Fake"); p.c_url.setText(url + "/v1"); p.c_model.setText("gpt-x"); p.c_key.setText("secret")
    p.save_cloud()
    assert p.cloud_combo.count() == 2 and p.c_key.text() == ""
    p.test_cloud()
    assert wait_for(qapp, lambda: "Connected" in p.cloud_status.text()), p.cloud_status.text()
    assert p.default_combo.count() == 2
    p.route_combos[list(p.route_combos)[0]].setCurrentIndex(1)
    p._save_route(list(p.route_combos)[0], p.route_combos[list(p.route_combos)[0]])
    assert ctx.settings.get("route.character").startswith("cloud-")
