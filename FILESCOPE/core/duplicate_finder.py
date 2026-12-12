"""Yinelenen dosya tespiti.

Aşamalar
1. Gezinti: dosyalar boyuta göre gruplanır (tek boyutlu dosyalar elenir; yalnızca
   benzersiz-boyut -> ilk yol tutulur, RAM sınırlıdır).
2. Kısmi karma: aynı boyutlu adayların ilk 64 KiB'ı SHA-256 ile karşılaştırılır.
3. Tam SHA-256: kısmi karması eşleşenlerin tüm içeriği 1 MiB parçalarla okunur.

Hiçbir dosya silinmez veya değiştirilmez.
"""
from __future__ import annotations

import hashlib
import logging
import os
import stat as stat_mod
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable

from .file_scanner import ScanProgress, walk_files  # noqa: F401  (ScanProgress yeniden dışa aktarım)
from .safety import build_exclude_set

log = logging.getLogger(__name__)

PARTIAL_BYTES = 64 * 1024
CHUNK = 1024 * 1024

STAGE_WALK = "walk"
STAGE_PARTIAL = "partial"
STAGE_FULL = "full"


@dataclass
class DuplicateGroup:
    size: int
    digest: str
    paths: list

    @property
    def wasted(self) -> int:
        return self.size * (len(self.paths) - 1)


@dataclass
class DupProgress:
    stage: str = STAGE_WALK
    files_seen: int = 0
    done: int = 0
    total: int = 0
    current: str = ""
    elapsed: float = 0.0


@dataclass
class DuplicateResult:
    roots: list
    status: str = "completed"
    groups: list = field(default_factory=list)
    files_scanned: int = 0
    candidate_files: int = 0
    hashed_bytes: int = 0
    error_count: int = 0
    duration: float = 0.0
    min_size: int = 0

    @property
    def wasted_total(self) -> int:
        return sum(g.wasted for g in self.groups)

    @property
    def completed(self) -> bool:
        return self.status == "completed"


def hash_file(path: str, cancel=None, limit: int | None = None) -> str | None:
    """SHA-256 (tamamı ya da ilk `limit` bayt). İptalde None döner; hata OSError fırlatır."""
    h = hashlib.sha256()
    remaining = limit
    with open(path, "rb") as fh:
        while True:
            if cancel is not None and cancel.is_set():
                return None
            n = CHUNK if remaining is None else min(CHUNK, remaining)
            if n == 0:
                break
            block = fh.read(n)
            if not block:
                break
            h.update(block)
            if remaining is not None:
                remaining -= len(block)
    return h.hexdigest()


def find_duplicates(roots, min_size: int = 1, excludes=(), skip_system: bool = True,
                    skip_hidden: bool = False, cancel=None,
                    progress: Callable[[DupProgress], None] | None = None) -> DuplicateResult:
    if isinstance(roots, (str, os.PathLike)):
        roots = [roots]
    roots = [os.path.abspath(r) for r in roots]
    min_size = max(1, int(min_size))  # 0 baytlık dosyalar yinelenen sayılmaz
    excl = build_exclude_set(excludes, skip_system)
    t0 = time.monotonic()
    res = DuplicateResult(roots=roots, min_size=min_size)
    prog = DupProgress()
    last = 0.0

    def emit(force=False):
        nonlocal last
        now = time.monotonic()
        if progress and (force or now - last >= 0.1):
            last = now
            prog.elapsed = now - t0
            progress(prog)

    def cancelled() -> bool:
        return cancel is not None and cancel.is_set()

    def on_error(path, exc):
        res.error_count += 1
        if res.error_count <= 200:
            log.warning("Yinelenen aramada erişilemedi: %s (%s)", path, exc)

    # --- 1. boyuta göre gruplama -------------------------------------------------
    first: dict[int, str] = {}
    multi: dict[int, list] = {}
    seen_inodes: set[tuple[int, int]] = set()
    for root in roots:
        for path, st in walk_files(root, excl, skip_hidden, cancel, on_error):
            if not stat_mod.S_ISREG(st.st_mode):
                continue
            prog.files_seen += 1
            res.files_scanned += 1
            size = st.st_size
            if size < min_size:
                continue
            if st.st_nlink > 1 and st.st_ino:
                key = (st.st_dev, st.st_ino)
                if key in seen_inodes:      # aynı verinin sert bağlantısı kopya değildir
                    continue
                seen_inodes.add(key)
            if size in multi:
                multi[size].append(path)
            elif size in first:
                multi[size] = [first.pop(size), path]
            else:
                first[size] = path
            if prog.files_seen & 0x1FF == 0:
                prog.current = path
                emit()
    first.clear()
    emit(True)
    if cancelled():
        return _finish(res, t0, "cancelled")

    res.candidate_files = sum(len(v) for v in multi.values())

    # --- 2. kısmi karma ----------------------------------------------------------
    prog.stage, prog.done, prog.total = STAGE_PARTIAL, 0, res.candidate_files
    partial_groups: dict[tuple[int, str], list] = defaultdict(list)
    for size, paths in multi.items():
        for p in paths:
            if cancelled():
                return _finish(res, t0, "cancelled")
            prog.current = p
            prog.done += 1
            try:
                d = hash_file(p, cancel, limit=PARTIAL_BYTES)
            except OSError as exc:
                on_error(p, exc)
                continue
            if d is None:
                return _finish(res, t0, "cancelled")
            partial_groups[(size, d)].append(p)
            emit()
    multi.clear()
    candidates = {k: v for k, v in partial_groups.items() if len(v) > 1}
    partial_groups.clear()

    # --- 3. tam karma ------------------------------------------------------------
    prog.stage, prog.done = STAGE_FULL, 0
    prog.total = sum(len(v) for v in candidates.values())
    groups: list[DuplicateGroup] = []
    for (size, pdigest), paths in candidates.items():
        if size <= PARTIAL_BYTES:           # kısmi karma zaten tüm içerik
            groups.append(DuplicateGroup(size, pdigest, sorted(paths)))
            prog.done += len(paths)
            continue
        by_full: dict[str, list] = defaultdict(list)
        for p in paths:
            if cancelled():
                return _finish(res, t0, "cancelled", groups)
            prog.current = p
            prog.done += 1
            try:
                d = hash_file(p, cancel)
            except OSError as exc:
                on_error(p, exc)
                continue
            if d is None:
                return _finish(res, t0, "cancelled", groups)
            res.hashed_bytes += size
            by_full[d].append(p)
            emit()
        for d, ps in by_full.items():
            if len(ps) > 1:
                groups.append(DuplicateGroup(size, d, sorted(ps)))
    return _finish(res, t0, "completed", groups)


def _finish(res: DuplicateResult, t0: float, status: str, groups=None) -> DuplicateResult:
    res.status = status
    res.groups = sorted(groups or [], key=lambda g: g.wasted, reverse=True)
    res.duration = time.monotonic() - t0
    return res
