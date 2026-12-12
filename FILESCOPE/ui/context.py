"""Uygulama bağlamı: ayarlar, veritabanı, görev yöneticisi ve sayfalar arası paylaşılan durum."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

from config import Settings
from core.database import Database
from core.duplicate_finder import DuplicateResult, find_duplicates
from core.file_scanner import ScanOptions, ScanResult, scan
from core.system_info import disk_for_path, list_disks

from .workers import TaskManager

log = logging.getLogger(__name__)


@dataclass
class ScanOutcome:
    result: ScanResult
    scan_id: int | None = None


class AppContext(QObject):
    scan_finished = Signal(object)       # ScanOutcome (tamamlanan veya iptal edilen)
    duplicates_finished = Signal(object)  # DuplicateResult
    data_changed = Signal()              # veritabanı değişti -> sayfalar yenilensin
    settings_changed = Signal()

    def __init__(self, settings: Settings, db: Database, settings_file=None, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.db = db
        self._settings_file = settings_file
        self.tasks = TaskManager(self)
        self.last_outcome: ScanOutcome | None = None
        self.tasks.finished.connect(self._on_finished)

    # -- ayarlar -----------------------------------------------------------------
    def save_settings(self) -> None:
        self.settings.save(self._settings_file)
        self.settings_changed.emit()

    def scan_options(self) -> ScanOptions:
        s = self.settings
        return ScanOptions(top_files_limit=s.top_files_limit, excludes=tuple(s.excluded_folders),
                           skip_system=s.skip_system_folders, skip_hidden=s.skip_hidden)

    # -- görevler ----------------------------------------------------------------
    def start_scan(self, root: str, label: str = "") -> bool:
        opts = self.scan_options()
        save = self.settings.save_scans

        def job(cancel, emit):
            res = scan(root, opts, cancel, emit)
            sid = None
            if res.completed and save:
                sid = self.db.save_scan(res, disk_for_path(res.root, list_disks()))
            return ScanOutcome(res, sid)

        return self.tasks.run("scan", label or root, job)

    def start_duplicates(self, roots: list[str]) -> bool:
        s = self.settings
        min_size = max(1, s.min_duplicate_size_kb * 1024)

        def job(cancel, emit):
            return find_duplicates(roots, min_size=min_size, excludes=tuple(s.excluded_folders),
                                   skip_system=s.skip_system_folders, skip_hidden=s.skip_hidden,
                                   cancel=cancel, progress=emit)

        return self.tasks.run("dup", ", ".join(roots), job)

    def _on_finished(self, kind: str, result) -> None:
        if kind == "scan":
            self.last_outcome = result
            self.scan_finished.emit(result)
            if result.scan_id is not None:
                self.data_changed.emit()
        elif kind == "dup":
            self.duplicates_finished.emit(result)
