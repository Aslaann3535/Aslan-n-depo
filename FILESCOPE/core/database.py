"""SQLite veritabanı: tarama geçmişi, disk anlık görüntüleri, karşılaştırma, yedekleme."""
from __future__ import annotations

import logging
import os
import sqlite3
import threading
import time
from pathlib import Path

from .file_scanner import FileEntry, ScanResult, categorize
from .system_info import DiskInfo, disk_for_path

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    root TEXT NOT NULL,
    started_at REAL NOT NULL,
    duration REAL NOT NULL,
    status TEXT NOT NULL,
    total_size INTEGER NOT NULL,
    file_count INTEGER NOT NULL,
    dir_count INTEGER NOT NULL,
    error_count INTEGER NOT NULL,
    disk_total INTEGER,
    disk_used INTEGER,
    disk_free INTEGER,
    disk_mount TEXT,
    options TEXT
);
CREATE INDEX IF NOT EXISTS idx_scans_root ON scans(root, started_at);
CREATE TABLE IF NOT EXISTS scan_files (
    scan_id INTEGER NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    path TEXT NOT NULL, size INTEGER NOT NULL, mtime REAL
);
CREATE INDEX IF NOT EXISTS idx_scan_files ON scan_files(scan_id, size DESC);
CREATE TABLE IF NOT EXISTS scan_dirs (
    scan_id INTEGER NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    path TEXT NOT NULL, size INTEGER NOT NULL, files INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_scan_dirs ON scan_dirs(scan_id, size DESC);
CREATE TABLE IF NOT EXISTS scan_exts (
    scan_id INTEGER NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    ext TEXT NOT NULL, category TEXT NOT NULL, count INTEGER NOT NULL, size INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_scan_exts ON scan_exts(scan_id);
CREATE TABLE IF NOT EXISTS disk_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, mountpoint TEXT NOT NULL,
    total INTEGER NOT NULL, used INTEGER NOT NULL, free INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_snap ON disk_snapshots(mountpoint, ts);
"""

STORED_DIR_LIMIT = 5000


class Database:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        if str(path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        try:
            self._conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass
        with self._lock, self._conn:
            self._conn.executescript(SCHEMA)
            self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ------------------------------------------------------------------ taramalar
    def save_scan(self, result: ScanResult, disk: DiskInfo | None = None) -> int:
        import json

        disk = disk or disk_for_path(result.root)
        dirs = sorted(result.dir_sizes.items(), key=lambda kv: kv[1][0], reverse=True)[:STORED_DIR_LIMIT]
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO scans(root,started_at,duration,status,total_size,file_count,dir_count,"
                "error_count,disk_total,disk_used,disk_free,disk_mount,options) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (result.root, result.started_at, result.duration, result.status, result.total_size,
                 result.file_count, result.dir_count, result.error_count,
                 disk.total if disk else None, disk.used if disk else None, disk.free if disk else None,
                 disk.mountpoint if disk else None, json.dumps(result.options)))
            sid = cur.lastrowid
            self._conn.executemany(
                "INSERT INTO scan_files VALUES (?,?,?,?)",
                ((sid, f.path, f.size, f.mtime) for f in result.top_files))
            self._conn.executemany(
                "INSERT INTO scan_dirs VALUES (?,?,?,?)",
                ((sid, p, s, c) for p, (s, c) in dirs))
            self._conn.executemany(
                "INSERT INTO scan_exts VALUES (?,?,?,?,?)",
                ((sid, ext, categorize(ext), c, s) for ext, (c, s) in result.ext_stats.items()))
            if disk:
                self._snapshot(disk)
        log.info("Tarama kaydedildi: id=%s root=%s size=%s", sid, result.root, result.total_size)
        return sid

    def list_scans(self, limit: int = 200, root: str | None = None) -> list[dict]:
        q = "SELECT * FROM scans"
        args: list = []
        if root:
            q += " WHERE root=?"
            args.append(root)
        q += " ORDER BY started_at DESC, id DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(q, args)]

    def get_scan(self, scan_id: int) -> dict | None:
        with self._lock:
            r = self._conn.execute("SELECT * FROM scans WHERE id=?", (scan_id,)).fetchone()
        return dict(r) if r else None

    def latest_scan(self) -> dict | None:
        rows = self.list_scans(1)
        return rows[0] if rows else None

    def scan_files(self, scan_id: int, limit: int | None = None) -> list[FileEntry]:
        q = "SELECT path,size,mtime FROM scan_files WHERE scan_id=? ORDER BY size DESC"
        args: list = [scan_id]
        if limit:
            q += " LIMIT ?"
            args.append(limit)
        with self._lock:
            return [FileEntry(r["path"], r["size"], r["mtime"] or 0.0) for r in self._conn.execute(q, args)]

    def scan_dirs(self, scan_id: int) -> dict[str, tuple[int, int]]:
        with self._lock:
            return {r["path"]: (r["size"], r["files"]) for r in
                    self._conn.execute("SELECT path,size,files FROM scan_dirs WHERE scan_id=?", (scan_id,))}

    def scan_exts(self, scan_id: int) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT ext,category,count,size FROM scan_exts WHERE scan_id=? ORDER BY size DESC", (scan_id,))]

    def load_result(self, scan_id: int) -> ScanResult | None:
        """Kayıtlı bir taramayı ScanResult olarak yeniden oluşturur."""
        import json

        row = self.get_scan(scan_id)
        if not row:
            return None
        res = ScanResult(root=row["root"], started_at=row["started_at"], duration=row["duration"],
                         status=row["status"], total_size=row["total_size"], file_count=row["file_count"],
                         dir_count=row["dir_count"], error_count=row["error_count"])
        res.top_files = self.scan_files(scan_id)
        res.dir_sizes = self.scan_dirs(scan_id)
        res.ext_stats = {e["ext"]: [e["count"], e["size"]] for e in self.scan_exts(scan_id)}
        try:
            res.options = json.loads(row["options"] or "{}")
        except ValueError:
            res.options = {}
        return res

    def delete_scan(self, scan_id: int) -> None:
        """Yalnızca veritabanı kaydını siler; diskteki dosyalara dokunmaz."""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM scans WHERE id=?", (scan_id,))

    # --------------------------------------------------------------- karşılaştırma
    def compare_scans(self, old_id: int, new_id: int) -> dict:
        a, b = self.get_scan(old_id), self.get_scan(new_id)
        if not a or not b:
            raise KeyError("Tarama bulunamadı")

        def diff_map(old: dict, new: dict) -> list[dict]:
            out = []
            for k in set(old) | set(new):
                o, n = old.get(k, 0), new.get(k, 0)
                if o != n:
                    out.append({"key": k, "old": o, "new": n, "delta": n - o})
            out.sort(key=lambda d: abs(d["delta"]), reverse=True)
            return out

        dirs_a = {p: s for p, (s, _) in self.scan_dirs(old_id).items()}
        dirs_b = {p: s for p, (s, _) in self.scan_dirs(new_id).items()}
        exts_a = {e["ext"]: e["size"] for e in self.scan_exts(old_id)}
        exts_b = {e["ext"]: e["size"] for e in self.scan_exts(new_id)}
        files_a = {f.path: f.size for f in self.scan_files(old_id)}
        files_b = {f.path: f.size for f in self.scan_files(new_id)}
        same_root = a["root"] == b["root"]
        return {
            "old": a, "new": b, "same_root": same_root,
            "total_delta": b["total_size"] - a["total_size"],
            "file_delta": b["file_count"] - a["file_count"],
            "dirs": diff_map(dirs_a, dirs_b),
            "exts": diff_map(exts_a, exts_b),
            "new_files": [{"path": p, "size": s} for p, s in sorted(files_b.items(), key=lambda kv: -kv[1])
                          if p not in files_a][:200],
            "removed_files": [{"path": p, "size": s} for p, s in sorted(files_a.items(), key=lambda kv: -kv[1])
                              if p not in files_b][:200],
        }

    # ---------------------------------------------------------- disk anlık görüntüleri
    def _snapshot(self, d: DiskInfo, ts: float | None = None) -> None:
        self._conn.execute("INSERT INTO disk_snapshots(ts,mountpoint,total,used,free) VALUES (?,?,?,?,?)",
                           (ts or time.time(), d.mountpoint, d.total, d.used, d.free))

    def record_disk_snapshots(self, disks: list[DiskInfo], min_interval: float = 3600.0) -> int:
        """Her diskin kullanımını kaydeder (son kayıttan `min_interval` sn geçtiyse)."""
        n = 0
        now = time.time()
        with self._lock, self._conn:
            for d in disks:
                last = self._conn.execute("SELECT MAX(ts) FROM disk_snapshots WHERE mountpoint=?",
                                          (d.mountpoint,)).fetchone()[0]
                if last is None or now - last >= min_interval:
                    self._snapshot(d, now)
                    n += 1
        return n

    def disk_history(self, mountpoint: str) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT ts,total,used,free FROM disk_snapshots WHERE mountpoint=? ORDER BY ts", (mountpoint,))]

    def snapshot_mountpoints(self) -> list[str]:
        with self._lock:
            return [r[0] for r in self._conn.execute("SELECT DISTINCT mountpoint FROM disk_snapshots ORDER BY 1")]

    def root_history(self, root: str) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT id,started_at AS ts,total_size,file_count FROM scans "
                "WHERE root=? AND status='completed' ORDER BY started_at", (root,))]

    def scan_roots(self) -> list[str]:
        with self._lock:
            return [r[0] for r in self._conn.execute("SELECT DISTINCT root FROM scans ORDER BY 1")]

    # ------------------------------------------------------------------ yedekleme
    def backup(self, dest: str | os.PathLike | None = None) -> Path:
        """SQLite çevrimiçi yedekleme API'siyle tutarlı bir kopya oluşturur."""
        if dest is None:
            stamp = time.strftime("%Y%m%d-%H%M%S")
            dest = self.path.parent / "backups" / f"filescope-{stamp}.db"
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            target = sqlite3.connect(str(dest))
            try:
                self._conn.backup(target)
            finally:
                target.close()
        log.info("Veritabanı yedeklendi: %s", dest)
        return dest
