"""SQLite: ayarlar, kullanım geçmişi, performans kayıtları, rapor geçmişi."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any, Optional

from .logger import get_logger

log = get_logger("db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage_history (
    ts REAL NOT NULL, cpu REAL, ram REAL, gpu REAL,
    disk_read REAL, disk_write REAL, net_down REAL, net_up REAL);
CREATE INDEX IF NOT EXISTS idx_usage_ts ON usage_history(ts);
CREATE TABLE IF NOT EXISTS perf_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,
    kind TEXT NOT NULL, name TEXT, value REAL, detail TEXT);
CREATE INDEX IF NOT EXISTS idx_perf_ts ON perf_records(ts);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,
    title TEXT NOT NULL, body TEXT NOT NULL, data TEXT);
"""


class Database:
    """Thread-safe (tek bağlantı + kilit) SQLite sarmalayıcısı."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()
        log.info("Veritabanı açıldı: %s", path)

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.commit()
                self._conn.close()
            except sqlite3.Error:
                log.exception("Veritabanı kapatılamadı")

    # ------------------------------------------------------------- ayarlar
    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return default

    def set_setting(self, key: str, value: Any) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))
            self._conn.commit()

    # ------------------------------------------------------ kullanım geçmişi
    def add_usage(self, cpu, ram, gpu, disk_read, disk_write, net_down, net_up,
                  ts: Optional[float] = None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO usage_history VALUES(?,?,?,?,?,?,?,?)",
                (ts or time.time(), cpu, ram, gpu, disk_read, disk_write, net_down, net_up))
            self._conn.commit()

    def usage_between(self, t0: float, t1: Optional[float] = None) -> list[sqlite3.Row]:
        t1 = t1 or time.time()
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM usage_history WHERE ts BETWEEN ? AND ? ORDER BY ts", (t0, t1)).fetchall()

    def usage_summary(self, seconds: float) -> dict:
        """Son N saniyenin ortalama/maksimum kullanım özeti (boşsa count=0)."""
        t0 = time.time() - seconds
        with self._lock:
            r = self._conn.execute(
                "SELECT COUNT(*) n, AVG(cpu) cpu_avg, MAX(cpu) cpu_max, AVG(ram) ram_avg, MAX(ram) ram_max,"
                " AVG(gpu) gpu_avg, MAX(gpu) gpu_max, MAX(disk_read) dr_max, MAX(disk_write) dw_max,"
                " MAX(net_down) nd_max, MAX(net_up) nu_max FROM usage_history WHERE ts>=?", (t0,)).fetchone()
        d = dict(r)
        d["count"] = d.pop("n")
        return d

    # --------------------------------------------------- performans kayıtları
    def add_perf_record(self, kind: str, name: str = "", value: Optional[float] = None,
                        detail: str = "", ts: Optional[float] = None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO perf_records(ts,kind,name,value,detail) VALUES(?,?,?,?,?)",
                (ts or time.time(), kind, name, value, detail))
            self._conn.commit()

    def recent_perf_records(self, limit: int = 100) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM perf_records ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()

    # ----------------------------------------------------------- raporlar
    def add_report(self, title: str, body: str, data: Optional[dict] = None) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO reports(ts,title,body,data) VALUES(?,?,?,?)",
                (time.time(), title, body, json.dumps(data, default=str) if data else None))
            self._conn.commit()
            return int(cur.lastrowid)

    def list_reports(self, limit: int = 50) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(
                "SELECT id,ts,title FROM reports ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()

    def get_report(self, report_id: int) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()

    # ------------------------------------------------------------- bakım
    def prune(self, keep_days: int = 30) -> None:
        cutoff = time.time() - keep_days * 86400
        with self._lock:
            self._conn.execute("DELETE FROM usage_history WHERE ts<?", (cutoff,))
            self._conn.execute("DELETE FROM perf_records WHERE ts<?", (cutoff,))
            self._conn.commit()
