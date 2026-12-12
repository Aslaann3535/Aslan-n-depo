"""Arayüz entegrasyon testleri (offscreen Qt). Gerçek tarama/veritabanı/iş parçacıkları kullanılır."""
import os
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QCoreApplication, QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from config import Settings  # noqa: E402
from core.database import Database  # noqa: E402
from ui import theme  # noqa: E402
from ui.context import AppContext  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def pump(ms=20):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(cond, timeout=15.0):
    end = time.time() + timeout
    while time.time() < end:
        pump(15)
        if cond():
            return True
    return False


@pytest.fixture
def silent_boxes(monkeypatch):
    calls = []
    for name in ("warning", "information", "critical"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(lambda *a, _n=name, **k: calls.append((_n, a[1:3])) or QMessageBox.StandardButton.Ok))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    return calls


@pytest.fixture
def app_env(qapp, tmp_path, tree, silent_boxes):
    settings = Settings(default_scan_folder=str(tree), top_files_limit=1000)
    sfile = tmp_path / "data" / "settings.json"
    db = Database(tmp_path / "data" / "f.db")
    theme.apply_theme(qapp, "graphite")
    ctx = AppContext(settings, db, sfile)
    win = MainWindow(ctx)
    win.show()
    pump(50)
    yield ctx, win, tmp_path
    if ctx.tasks.busy:
        ctx.tasks.cancel()
    ctx.tasks.shutdown()
    win.explorer.shutdown()
    win.hide()
    win.deleteLater()
    pump(20)


def test_pages_navigate(app_env):
    ctx, win, _ = app_env
    for i in range(len(win.pages)):
        win.go(i)
        pump(220)
        assert win.stack.currentIndex() == i


def test_scan_saves_and_updates_pages(app_env, tree):
    ctx, win, tmp = app_env
    assert ctx.start_scan(str(tree))
    assert not ctx.start_scan(str(tree))            # aynı anda ikinci ağır görev reddedilir
    assert wait_until(lambda: not ctx.tasks.busy)
    pump(100)
    assert ctx.last_outcome.scan_id is not None
    row = ctx.db.latest_scan()
    assert row["total_size"] == 6400
    a = win.analysis
    assert a.result.total_size == 6400
    assert a.tree.topLevelItemCount() == 1 and a.tree.topLevelItem(0).childCount() >= 1
    assert a.sum_labels["Toplam boyut"].text() == "6.2 KB"
    assert len(win.dashboard.top_table.model_.files) == 4          # en büyük dosyalar gerçek veriden
    assert win.dashboard.top_table.model_.files[0].path.endswith("two.mp4")
    assert win.history.table.rowCount() == 1
    assert win.dashboard.quick_btn.isEnabled()


def test_ui_stays_responsive_during_scan(app_env, tmp_path):
    ctx, win, _ = app_env
    big = tmp_path / "big"
    for i in range(60):
        d = big / f"d{i}"
        d.mkdir(parents=True)
        for j in range(80):
            (d / f"f{j}.dat").write_bytes(b"x" * 64)
    ticks = []
    t = QTimer()
    t.timeout.connect(lambda: ticks.append(time.monotonic()))
    t.start(5)
    assert ctx.start_scan(str(big))
    assert wait_until(lambda: not ctx.tasks.busy)
    t.stop()
    assert ctx.last_outcome.result.file_count == 4800
    gaps = [b - a for a, b in zip(ticks, ticks[1:])]
    assert len(ticks) > 3 and max(gaps) < 1.0        # olay döngüsü hiç kilitlenmedi


def test_cancel_scan_is_safe(app_env, tmp_path):
    ctx, win, _ = app_env
    big = tmp_path / "big2"
    for i in range(120):
        d = big / f"d{i}"
        d.mkdir(parents=True)
        for j in range(100):
            (d / f"f{j}.dat").write_bytes(b"y")
    assert ctx.start_scan(str(big))
    pump(5)
    win.analysis.stop_scan()
    assert wait_until(lambda: not ctx.tasks.busy)
    pump(50)
    res = ctx.last_outcome.result
    assert res.status == "cancelled" and res.file_count < 12000
    assert ctx.last_outcome.scan_id is None                    # iptal edilen kayda geçmez
    assert ctx.db.list_scans() == []
    assert win.analysis.start_btn.isEnabled() and not win.analysis.stop_btn.isEnabled()
    assert ctx.start_scan(str(big))                            # tekrar başlatılabilir
    assert wait_until(lambda: not ctx.tasks.busy)
    assert ctx.last_outcome.result.status == "completed"


def test_close_while_scanning(app_env, tmp_path):
    ctx, win, _ = app_env
    big = tmp_path / "big3"
    for i in range(100):
        d = big / f"d{i}"
        d.mkdir(parents=True)
        for j in range(100):
            (d / f"f{j}.dat").write_bytes(b"z")
    ctx.start_scan(str(big))
    pump(5)
    assert win.close()                                          # soru 'Evet' ile kapanır, iş parçacığı bitirilir
    assert not ctx.tasks.busy or ctx.tasks.shutdown()


def test_duplicates_flow_and_delete_safety(app_env, tmp_path, monkeypatch):
    ctx, win, _ = app_env
    d = tmp_path / "dups"
    d.mkdir()
    for n in ("a.bin", "b.bin", "c.bin"):
        (d / n).write_bytes(b"same" * 40000)
    (d / "unique.bin").write_bytes(b"other" * 40000)
    ctx.settings.min_duplicate_size_kb = 1
    assert ctx.start_duplicates([str(d)])
    assert wait_until(lambda: not ctx.tasks.busy)
    pump(100)
    page = win.duplicates
    assert page.tree.topLevelItemCount() == 1 and page.tree.topLevelItem(0).childCount() == 3
    assert page.sum["Grup"].text() == "1"
    # Silme varsayılan KAPALI
    assert ctx.settings.allow_delete is False
    page._mark_all_but_oldest()
    assert not page.del_btn.isEnabled()
    page._delete_marked()                                         # kapalıyken hiçbir şey yapmaz
    assert len(list(d.iterdir())) == 4
    # Etkinleştirilince: onay gerekir
    ctx.settings.allow_delete = True
    page._update_buttons()
    assert page.del_btn.isEnabled()
    monkeypatch.setattr(page, "_confirm_delete", lambda paths, total: False)
    page._delete_marked()
    assert len(list(d.iterdir())) == 4                            # onay yok -> silinmedi
    # Grubun tüm kopyaları işaretliyse engellenir
    top = page.tree.topLevelItem(0)
    for i in range(3):
        top.child(i).setCheckState(0, Qt.CheckState.Checked)
    monkeypatch.setattr(page, "_confirm_delete", lambda paths, total: True)
    page._delete_marked()
    assert len(list(d.iterdir())) == 4
    # Onay + en az bir kopya korunuyor -> geri dönüşüm kutusu çağrılır
    moved = []
    import send2trash
    monkeypatch.setattr(send2trash, "send2trash", lambda p: (moved.append(p), os.remove(p)))
    page._mark_all_but_oldest()
    page._delete_marked()
    assert len(moved) == 2 and len(list(d.iterdir())) == 2
    assert page.tree.topLevelItemCount() == 0                     # tek kopya kalan grup listeden düştü


def test_large_files_filters(app_env, tree):
    ctx, win, _ = app_env
    ctx.start_scan(str(tree))
    assert wait_until(lambda: not ctx.tasks.busy)
    pump(100)
    p = win.large
    p.chips.set_index(3)
    p._chip_changed(3)
    p.custom.setValue(0.5)
    p.unit.setCurrentText("KB")
    p.apply()
    assert p.table.proxy.rowCount() == 2                          # 5000 B ve 1000 B >= 0.5 KB
    p.chips.set_index(0)
    p._chip_changed(0)
    assert p.table.proxy.rowCount() == 0                          # 100 MB üzeri yok -> boş (sahte veri yok)
    p.chips.set_index(3)
    p._chip_changed(3)
    p.search.setText("two")
    assert p.table.proxy.rowCount() == 1
    # boyuta göre sıralama
    p.search.setText("")
    p.table.sortByColumn(1, Qt.SortOrder.AscendingOrder)
    first = p.table.proxy.index(0, 0).data()
    assert first == "one.bin"
    p.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
    assert p.table.proxy.index(0, 0).data() == "one.bin"


def test_explorer(app_env, tree):
    ctx, win, _ = app_env
    ex = win.explorer
    ex.navigate(str(tree))
    names = {e.name for e in ex.model.entries}
    assert names == {"a", "b", "root.txt"}
    # klasörler üstte
    assert ex.proxy.index(0, 0).data() in ("a", "b")
    ex.cat.setCurrentText("Belge")
    assert {ex.proxy.index(r, 0).data() for r in range(ex.proxy.rowCount())} == {"a", "b", "root.txt"}
    ex.cat.setCurrentText("Video")
    assert {ex.proxy.index(r, 0).data() for r in range(ex.proxy.rowCount())} == {"a", "b"}   # yalnızca klasörler
    ex.cat.setCurrentIndex(0)
    ex.navigate(str(tree / "a"))
    assert {e.name for e in ex.model.entries} == {"deep", "one.bin"}
    ex._up()
    assert ex.current == str(tree)
    ex._back()
    assert ex.current == str(tree / "a")
    ex.table.selectRow(0)
    ex._show_props()
    assert "Tür" in ex.prop_body.text()
    ex.navigate(str(tree / "yok"))                                # geçersiz klasör: uyarı, çökme yok


def test_settings_persist(app_env, tmp_path):
    ctx, win, _ = app_env
    sp = win.settings_page
    sp.theme.setCurrentIndex(sp.theme.findData("light"))
    pump(50)
    assert theme.current_name() == "light"
    sp.top_limit.setValue(2500)
    sp.skip_hidden.setChecked(True)
    ctx2 = Settings.load(tmp_path / "data" / "settings.json")
    assert ctx2.theme == "light" and ctx2.top_files_limit == 2500 and ctx2.skip_hidden is True
    theme.apply_theme(QApplication.instance(), "graphite")


def test_history_compare_and_persistence(app_env, tree, tmp_path):
    ctx, win, _ = app_env
    ctx.start_scan(str(tree))
    assert wait_until(lambda: not ctx.tasks.busy)
    (tree / "b" / "big.iso").write_bytes(b"n" * 9000)
    ctx.start_scan(str(tree))
    assert wait_until(lambda: not ctx.tasks.busy)
    pump(100)
    h = win.history
    assert h.table.rowCount() == 2
    h.table.selectAll()
    assert h.cmp_btn.isEnabled() and not h.json_btn.isEnabled()
    ids = h._selected_ids()
    a, b = sorted(ids)
    d = ctx.db.compare_scans(a, b)
    assert d["total_delta"] == 9000
    # Uygulamayı yeniden açma: yeni bağlam aynı veritabanını görür
    ctx.db.close()
    db2 = Database(tmp_path / "data" / "f.db")
    assert len(db2.list_scans()) == 2
    ctx2 = AppContext(Settings(), db2, tmp_path / "data" / "s2.json")
    win2 = MainWindow(ctx2)
    assert win2.analysis.result.total_size == 6400 + 9000
    assert win2.history.table.rowCount() == 2
    assert len(win2.dashboard.top_table.model_.files) == 5
    win2.explorer.shutdown()
    win2.deleteLater()
    ctx.db = db2          # fixture teardown güvenli kalsın
