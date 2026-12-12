"""Tarama raporlarını JSON ve CSV olarak dışa aktarma."""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from config import APP_NAME, APP_VERSION

from .database import Database


def build_report(db: Database, scan_id: int) -> dict:
    scan = db.get_scan(scan_id)
    if scan is None:
        raise KeyError(f"Tarama bulunamadı: {scan_id}")
    scan = dict(scan)
    scan.pop("options", None)
    return {
        "generator": f"{APP_NAME} {APP_VERSION}",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "scan": scan,
        "folders": [{"path": p, "size": s, "files": c} for p, (s, c) in
                    sorted(db.scan_dirs(scan_id).items(), key=lambda kv: -kv[1][0])],
        "largest_files": [{"path": f.path, "size": f.size, "modified": f.mtime} for f in db.scan_files(scan_id)],
        "extensions": db.scan_exts(scan_id),
    }


def export_json(db: Database, scan_id: int, dest: str | Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(build_report(db, scan_id), indent=2, ensure_ascii=False), encoding="utf-8")
    return dest


def export_csv(db: Database, scan_id: int, dest: str | Path) -> Path:
    """Tek tablo: type=summary|folder|file|extension. Excel için UTF-8 BOM'lu."""
    rep = build_report(db, scan_id)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["type", "path_or_name", "size_bytes", "count", "modified"])
        s = rep["scan"]
        w.writerow(["summary", s["root"], s["total_size"], s["file_count"], s["started_at"]])
        for d in rep["folders"]:
            w.writerow(["folder", d["path"], d["size"], d["files"], ""])
        for f in rep["largest_files"]:
            w.writerow(["file", f["path"], f["size"], 1, f["modified"]])
        for e in rep["extensions"]:
            w.writerow(["extension", e["ext"], e["size"], e["count"], ""])
    return dest


def export_report(db: Database, scan_id: int, dest: str | Path) -> Path:
    """Uzantıya göre biçim seçer (.json / .csv)."""
    ext = Path(dest).suffix.lower()
    if ext == ".json":
        return export_json(db, scan_id, dest)
    if ext == ".csv":
        return export_csv(db, scan_id, dest)
    raise ValueError("Desteklenen biçimler: .json, .csv")
