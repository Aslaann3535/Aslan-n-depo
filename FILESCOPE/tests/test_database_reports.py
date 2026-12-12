import csv
import json
import time

import pytest

from config import Settings
from core.database import Database
from core.file_scanner import ScanOptions, scan
from core.reports import export_csv, export_json, export_report
from core.system_info import DiskInfo, list_disks, disk_for_path, system_summary


def test_save_and_load_roundtrip(tree, tmp_path):
    db = Database(tmp_path / "t.db")
    r = scan(str(tree))
    sid = db.save_scan(r)
    row = db.get_scan(sid)
    assert row["total_size"] == 6400 and row["file_count"] == 5 and row["status"] == "completed"
    back = db.load_result(sid)
    assert back.total_size == r.total_size
    assert [f.path for f in back.top_files] == [f.path for f in r.top_files]
    assert back.ext_stats[".mp4"] == [1, 5000]
    assert db.latest_scan()["id"] == sid


def test_persistence_across_reopen(tree, tmp_path):
    p = tmp_path / "persist.db"
    db = Database(p)
    sid = db.save_scan(scan(str(tree)))
    db.close()
    db2 = Database(p)
    assert db2.get_scan(sid)["root"] == str(tree)
    assert len(db2.list_scans()) == 1


def test_delete_scan_cascades(tree, tmp_path):
    db = Database(tmp_path / "t.db")
    sid = db.save_scan(scan(str(tree)))
    db.delete_scan(sid)
    assert db.get_scan(sid) is None and db.scan_files(sid) == [] and db.scan_exts(sid) == []
    assert (tree / "root.txt").exists()          # dosyalara dokunulmadı


def test_compare_scans(tree, tmp_path):
    db = Database(tmp_path / "t.db")
    a = db.save_scan(scan(str(tree)))
    (tree / "b" / "new.iso").write_bytes(b"n" * 4000)
    (tree / "a" / "one.bin").unlink()
    b = db.save_scan(scan(str(tree)))
    c = db.compare_scans(a, b)
    assert c["same_root"] and c["total_delta"] == 4000 - 1000
    assert any(f["path"].endswith("new.iso") for f in c["new_files"])
    assert any(f["path"].endswith("one.bin") for f in c["removed_files"])
    assert c["exts"][0]["key"] == ".iso" and c["exts"][0]["delta"] == 4000
    assert db.compare_scans(a, a)["dirs"] == []
    with pytest.raises(KeyError):
        db.compare_scans(a, 999)


def test_exports(tree, tmp_path):
    db = Database(tmp_path / "t.db")
    sid = db.save_scan(scan(str(tree)))
    j = export_json(db, sid, tmp_path / "out" / "r.json")
    data = json.loads(j.read_text(encoding="utf-8"))
    assert data["scan"]["total_size"] == 6400 and len(data["largest_files"]) == 4
    c = export_csv(db, sid, tmp_path / "r.csv")
    rows = list(csv.reader(c.open(encoding="utf-8-sig")))
    assert rows[0][0] == "type" and rows[1][0] == "summary"
    assert {r[0] for r in rows[1:]} == {"summary", "folder", "file", "extension"}
    assert export_report(db, sid, tmp_path / "x.json").exists()
    with pytest.raises(ValueError):
        export_report(db, sid, tmp_path / "x.xml")


def test_backup_is_valid_db(tree, tmp_path):
    db = Database(tmp_path / "t.db")
    sid = db.save_scan(scan(str(tree)))
    dest = db.backup(tmp_path / "bk" / "b.db")
    assert Database(dest).get_scan(sid)["total_size"] == 6400
    auto = db.backup()
    assert auto.parent.name == "backups" and auto.exists()


def test_disk_snapshots_and_history(tmp_path):
    db = Database(tmp_path / "t.db")
    d = DiskInfo("dev", "/m", "ext4", 1000, 400, 600)
    assert db.record_disk_snapshots([d]) == 1
    assert db.record_disk_snapshots([d], min_interval=3600) == 0      # çok sık kaydetme
    assert db.record_disk_snapshots([d], min_interval=0) == 1
    h = db.disk_history("/m")
    assert len(h) == 2 and h[0]["used"] == 400
    assert db.snapshot_mountpoints() == ["/m"]


def test_system_info_real():
    disks = list_disks()
    assert disks and all(d.total > 0 and d.used + d.free <= d.total * 1.01 for d in disks)
    assert disk_for_path("/") is not None
    assert system_summary()["cpu_count"] >= 1


def test_settings_roundtrip_and_corruption(tmp_path):
    p = tmp_path / "s.json"
    s = Settings(theme="black", excluded_folders=["/x"], allow_delete=False, top_files_limit=1234)
    s.save(p)
    s2 = Settings.load(p)
    assert s2.theme == "black" and s2.excluded_folders == ["/x"] and s2.top_files_limit == 1234
    assert Settings().allow_delete is False                         # silme varsayılan KAPALI
    p.write_text("{bozuk json", encoding="utf-8")
    s3 = Settings.load(p)
    assert s3.theme == "graphite"
    p.write_text(json.dumps({"theme": 5, "allow_delete": "yes", "bilinmeyen": 1, "top_files_limit": 99999999}))
    s4 = Settings.load(p)
    assert s4.theme == "graphite" and s4.allow_delete is False and s4.top_files_limit == 200_000
