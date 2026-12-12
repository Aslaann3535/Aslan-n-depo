import os
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from core.database import Database
from ui.main_window import MainWindow
from ui.widgets import theme


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion"); a.setStyleSheet(theme.STYLESHEET)
    return a


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def test_window_runs_and_shuts_down_threads(app, tmp_path):
    db = Database(str(tmp_path / "ui.db"))
    w = MainWindow(db)
    w.show()
    pump(app, 3.0)
    assert w._last, "örnek verisi gelmedi"
    for i in range(len(w.pages)):          # her sayfa hatasız açılmalı
        w.nav.select(i)
        pump(app, 0.4)
    assert all(t.isRunning() for t in w.threads)
    w.close()
    assert all(t.isFinished() for t in w.threads), "iş parçacıkları kapanışta durmadı"


def test_interval_change_persists(app, tmp_path):
    db = Database(str(tmp_path / "ui2.db"))
    w = MainWindow(db); w.show()
    w.combo.setCurrentIndex(0)
    pump(app, 1.5)
    assert w.sampler.interval == 0.5
    assert db.get_setting("refresh_interval") == 0.5
    w.close()
