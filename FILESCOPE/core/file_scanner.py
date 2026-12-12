"""Dizin tarayıcı.

Tasarım ilkeleri
- Yalnızca okur; hiçbir şeyi değiştirmez.
- Yinelemesiz (iteratif) gezinti: derin dizinlerde recursion limitine takılmaz.
- Sembolik bağlantı / junction takip edilmez -> döngü oluşamaz.
- RAM sınırlı: yalnızca en büyük N dosya (min-heap) ve belirli boyutun üstündeki
  klasör toplamları saklanır; dosya başına nesne tutulmaz.
- İptal: `cancel.is_set()` her girdide denetlenir, açık dizin tanıtıcıları kapatılır.
"""
from __future__ import annotations

import heapq
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Callable, Iterator, NamedTuple, Optional, Protocol

from .safety import build_exclude_set, norm

log = logging.getLogger(__name__)

STATUS_COMPLETED = "completed"
STATUS_CANCELLED = "cancelled"

NO_EXT = "(uzantısız)"

CATEGORIES: dict[str, frozenset[str]] = {
    "Görsel": frozenset(".jpg .jpeg .png .gif .bmp .tif .tiff .webp .svg .ico .heic .raw .psd .cr2 .nef".split()),
    "Video": frozenset(".mp4 .mkv .avi .mov .wmv .flv .webm .m4v .mpg .mpeg .ts .3gp".split()),
    "Ses": frozenset(".mp3 .wav .flac .aac .ogg .m4a .wma .opus .mid".split()),
    "Belge": frozenset(".pdf .doc .docx .xls .xlsx .ppt .pptx .txt .rtf .odt .ods .csv .md .epub".split()),
    "Arşiv": frozenset(".zip .rar .7z .tar .gz .bz2 .xz .iso .img .cab .tgz .dmg".split()),
    "Kod": frozenset(".py .js .ts .tsx .jsx .java .c .cpp .h .hpp .cs .go .rs .php .rb .html .css .json .xml "
                     ".yml .yaml .sql .sh .bat .ps1 .kt .swift".split()),
    "Uygulama": frozenset(".exe .dll .msi .sys .apk .app .bin .so .jar .appx .msix".split()),
}
OTHER_CATEGORY = "Diğer"
ALL_CATEGORIES = ("Görsel", "Video", "Ses", "Belge", "Arşiv", "Kod", "Uygulama", OTHER_CATEGORY)


def extension_of(name: str) -> str:
    ext = os.path.splitext(name)[1].lower()
    return ext if ext else NO_EXT


def categorize(ext_or_name: str) -> str:
    ext = ext_or_name.lower()
    if not ext.startswith("."):
        ext = os.path.splitext(ext)[1]
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return OTHER_CATEGORY


class FileEntry(NamedTuple):
    path: str
    size: int
    mtime: float


@dataclass
class ScanOptions:
    top_files_limit: int = 5000
    excludes: tuple = ()          # tam yol listesi (kullanıcı)
    skip_system: bool = True      # sanal/özel sistem klasörlerini atla
    skip_hidden: bool = False
    store_dir_min_size: int = 1 << 20   # >=1 MiB olan klasörler saklanır
    store_dir_max_depth: int = 3        # ya da kökten ≤3 derinlikteki tüm klasörler
    store_dir_limit: int = 200_000


@dataclass
class ScanProgress:
    files: int = 0
    dirs: int = 0
    bytes: int = 0
    errors: int = 0
    current: str = ""
    elapsed: float = 0.0


@dataclass
class ScanResult:
    root: str
    started_at: float
    duration: float = 0.0
    status: str = STATUS_COMPLETED
    total_size: int = 0
    file_count: int = 0
    dir_count: int = 0
    error_count: int = 0
    skipped_count: int = 0
    top_files: list = field(default_factory=list)          # list[FileEntry], büyükten küçüğe
    dir_sizes: dict = field(default_factory=dict)          # path -> (size, file_count)
    ext_stats: dict = field(default_factory=dict)          # ext -> [count, size]
    error_samples: list = field(default_factory=list)
    options: dict = field(default_factory=dict)

    @property
    def completed(self) -> bool:
        return self.status == STATUS_COMPLETED

    def category_stats(self) -> dict[str, list]:
        out: dict[str, list] = {}
        for ext, (cnt, size) in self.ext_stats.items():
            cat = categorize(ext) if ext != NO_EXT else OTHER_CATEGORY
            c = out.setdefault(cat, [0, 0])
            c[0] += cnt
            c[1] += size
        return out


class _Cancel(Protocol):
    def is_set(self) -> bool: ...


class _Frame:
    __slots__ = ("path", "it", "size", "files", "depth")

    def __init__(self, path: str, it, depth: int):
        self.path, self.it, self.size, self.files, self.depth = path, it, 0, 0, depth


def _is_reparse(entry: os.DirEntry) -> bool:
    try:
        if entry.is_symlink():
            return True
        junction = getattr(entry, "is_junction", None)
        return bool(junction()) if junction else False
    except OSError:
        return True


def _is_hidden(entry: os.DirEntry, st: Optional[os.stat_result] = None) -> bool:
    if entry.name.startswith("."):
        return True
    try:
        st = st or entry.stat(follow_symlinks=False)
        return bool(getattr(st, "st_file_attributes", 0) & 0x2)  # FILE_ATTRIBUTE_HIDDEN
    except OSError:
        return False


def scan(root: str, options: ScanOptions | None = None, cancel: _Cancel | None = None,
         progress: Callable[[ScanProgress], None] | None = None) -> ScanResult:
    """`root` altını tarar. Hatalı yolları atlar ve sayar; iptalde kısmi sonuç döner."""
    opts = options or ScanOptions()
    root = os.path.abspath(root)
    excl = build_exclude_set(opts.excludes, opts.skip_system)
    started_wall = time.time()
    t0 = time.monotonic()
    res = ScanResult(root=root, started_at=started_wall,
                     options={"top_files_limit": opts.top_files_limit, "skip_hidden": opts.skip_hidden,
                              "skip_system": opts.skip_system, "excludes": list(opts.excludes)})
    prog = ScanProgress()
    heap: list[tuple[int, str, float]] = []
    limit = max(1, opts.top_files_limit)
    seen_links: set[tuple[int, int]] = set()
    dir_sizes: dict[str, tuple[int, int]] = {}
    ext_stats: dict[str, list] = res.ext_stats

    def record_error(path: str, exc: BaseException) -> None:
        res.error_count += 1
        prog.errors = res.error_count
        if len(res.error_samples) < 50:
            res.error_samples.append(f"{path}: {exc}")
        if res.error_count <= 200:
            log.warning("Taramada erişilemedi: %s (%s)", path, exc)
        elif res.error_count == 201:
            log.warning("Çok sayıda erişim hatası; ayrıntılı günlük bu noktadan sonra kısıtlandı.")

    def is_cancelled() -> bool:
        return cancel is not None and cancel.is_set()

    if not os.path.isdir(root):
        raise NotADirectoryError(root)

    stack: list[_Frame] = []
    try:
        stack.append(_Frame(root, os.scandir(root), 0))
    except OSError as exc:
        record_error(root, exc)
        res.duration = time.monotonic() - t0
        return res
    prog.dirs = 1
    tick = 0
    last_emit = 0.0
    cancelled = False

    def emit(force: bool = False) -> None:
        nonlocal last_emit
        now = time.monotonic()
        if progress and (force or now - last_emit >= 0.1):
            last_emit = now
            prog.elapsed = now - t0
            progress(prog)

    try:
        while stack:
            tick += 1
            if is_cancelled():
                cancelled = True
                break
            if tick & 0xFF == 0:
                emit()
            fr = stack[-1]
            try:
                entry = next(fr.it)
            except StopIteration:
                _finish_frame(stack, dir_sizes, opts)
                continue
            except OSError as exc:
                record_error(fr.path, exc)
                _finish_frame(stack, dir_sizes, opts)
                continue

            try:
                if _is_reparse(entry):
                    res.skipped_count += 1
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if norm(entry.path) in excl or (opts.skip_hidden and _is_hidden(entry)):
                        res.skipped_count += 1
                        continue
                    try:
                        it = os.scandir(entry.path)
                    except OSError as exc:
                        record_error(entry.path, exc)
                        continue
                    stack.append(_Frame(entry.path, it, fr.depth + 1))
                    prog.dirs += 1
                    prog.current = entry.path
                    continue
                st = entry.stat(follow_symlinks=False)
            except OSError as exc:
                record_error(entry.path, exc)
                continue

            if opts.skip_hidden and _is_hidden(entry, st):
                res.skipped_count += 1
                continue
            # sert bağlantıların (hard link) aynı veriyi iki kez saymasını önle
            if st.st_nlink > 1 and st.st_ino:
                key = (st.st_dev, st.st_ino)
                if key in seen_links:
                    continue
                seen_links.add(key)

            size = st.st_size
            fr.size += size
            fr.files += 1
            prog.files += 1
            prog.bytes += size
            ext = extension_of(entry.name)
            es = ext_stats.get(ext)
            if es is None:
                ext_stats[ext] = [1, size]
            else:
                es[0] += 1
                es[1] += size
            if size > 0:
                item = (size, entry.path, st.st_mtime)
                if len(heap) < limit:
                    heapq.heappush(heap, item)
                elif size > heap[0][0]:
                    heapq.heapreplace(heap, item)
    finally:
        # İptal/hata durumunda açık dizin tanıtıcılarını kapat, kısmi toplamları yukarı aktar.
        while stack:
            try:
                stack[-1].it.close()
            except Exception:  # noqa: BLE001
                pass
            _finish_frame(stack, dir_sizes, opts, closing=True)

    res.file_count = prog.files
    res.dir_count = prog.dirs
    res.total_size = prog.bytes
    res.top_files = [FileEntry(p, s, m) for s, p, m in sorted(heap, reverse=True)]
    if len(dir_sizes) > opts.store_dir_limit:
        keep = heapq.nlargest(opts.store_dir_limit, dir_sizes.items(), key=lambda kv: kv[1][0])
        dir_sizes = dict(keep)
    dir_sizes.setdefault(root, (res.total_size, res.file_count))
    res.dir_sizes = dir_sizes
    res.duration = time.monotonic() - t0
    res.status = STATUS_CANCELLED if cancelled else STATUS_COMPLETED
    emit(force=True)
    return res


def _finish_frame(stack: list, dir_sizes: dict, opts: ScanOptions, closing: bool = False) -> None:
    fr = stack.pop()
    if not closing:
        try:
            fr.it.close()
        except Exception:  # noqa: BLE001
            pass
    if fr.depth <= opts.store_dir_max_depth or fr.size >= opts.store_dir_min_size:
        dir_sizes[fr.path] = (fr.size, fr.files)
    if stack:
        parent = stack[-1]
        parent.size += fr.size
        parent.files += fr.files


def walk_files(root: str, excludes: frozenset[str] = frozenset(), skip_hidden: bool = False,
               cancel: _Cancel | None = None,
               on_error: Callable[[str, BaseException], None] | None = None) -> Iterator[tuple[str, os.stat_result]]:
    """Dosyaları (yol, stat) olarak üretir. Bağlantıları izlemez; iptale duyarlıdır."""
    stack = []
    try:
        stack.append(os.scandir(root))
    except OSError as exc:
        if on_error:
            on_error(root, exc)
        return
    try:
        while stack:
            if cancel is not None and cancel.is_set():
                return
            try:
                entry = next(stack[-1])
            except StopIteration:
                stack.pop().close()
                continue
            except OSError as exc:
                if on_error:
                    on_error(root, exc)
                stack.pop().close()
                continue
            try:
                if _is_reparse(entry):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if norm(entry.path) in excludes or (skip_hidden and _is_hidden(entry)):
                        continue
                    try:
                        stack.append(os.scandir(entry.path))
                    except OSError as exc:
                        if on_error:
                            on_error(entry.path, exc)
                    continue
                st = entry.stat(follow_symlinks=False)
            except OSError as exc:
                if on_error:
                    on_error(entry.path, exc)
                continue
            if skip_hidden and _is_hidden(entry, st):
                continue
            yield entry.path, st
    finally:
        while stack:
            try:
                stack.pop().close()
            except Exception:  # noqa: BLE001
                pass
