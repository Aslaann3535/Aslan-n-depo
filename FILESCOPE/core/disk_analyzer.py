"""Tarama sonuçlarının analizi: klasör ağacı, büyük dosya süzme, kategori özeti."""
from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from .file_scanner import FileEntry, ScanResult, categorize

SIZE_FILTERS = {"100 MB": 100 << 20, "500 MB": 500 << 20, "1 GB": 1 << 30}


@dataclass(frozen=True)
class DirNode:
    path: str
    size: int
    files: int


class DirTree:
    """`dir_sizes` sözlüğünden ebeveyn->çocuk indeksi kurar.

    Saklanmamış (küçük/derin) ara klasörler atlanır; çocuk en yakın saklı atasına bağlanır.
    """

    def __init__(self, root: str, dir_sizes: dict[str, tuple[int, int]]):
        self.root = os.path.abspath(root)
        self.nodes: dict[str, DirNode] = {p: DirNode(p, s, f) for p, (s, f) in dir_sizes.items()}
        self._children: dict[str, list[DirNode]] = defaultdict(list)
        for path, node in self.nodes.items():
            if path == self.root:
                continue
            parent = os.path.dirname(path)
            while parent and parent != self.root and parent not in self.nodes:
                nxt = os.path.dirname(parent)
                if nxt == parent:
                    break
                parent = nxt
            if parent in self.nodes or parent == self.root:
                self._children[parent].append(node)
        for lst in self._children.values():
            lst.sort(key=lambda n: n.size, reverse=True)

    @classmethod
    def from_result(cls, result: ScanResult) -> "DirTree":
        return cls(result.root, result.dir_sizes)

    @property
    def root_node(self) -> DirNode:
        return self.nodes.get(self.root, DirNode(self.root, 0, 0))

    def children(self, path: str) -> list[DirNode]:
        return self._children.get(path, [])

    def top_folders(self, n: int = 20) -> list[DirNode]:
        items = [x for x in self.nodes.values() if x.path != self.root]
        return sorted(items, key=lambda x: x.size, reverse=True)[:n]

    def sunburst(self, max_depth: int = 3, min_fraction: float = 0.01) -> list[dict]:
        """Halka grafiği için düz liste: {path,name,size,depth,start,span} (start/span 0-1)."""
        total = self.root_node.size
        out: list[dict] = []
        if total <= 0:
            return out

        def walk(path: str, depth: int, start: float, span: float, size: int) -> None:
            kids = self.children(path)
            kid_sum = sum(k.size for k in kids)
            pos = start
            for k in kids:
                frac = k.size / total
                if frac < min_fraction:
                    continue
                k_span = k.size / total
                out.append({"path": k.path, "name": os.path.basename(k.path) or k.path,
                            "size": k.size, "depth": depth, "start": pos, "span": k_span})
                if depth < max_depth:
                    walk(k.path, depth + 1, pos, k_span, k.size)
                pos += k_span
            return

        walk(self.root, 1, 0.0, 1.0, total)
        return out


def filter_files(files: Iterable[FileEntry], min_size: int = 0, max_size: int | None = None,
                 category: str | None = None, name_contains: str = "") -> list[FileEntry]:
    needle = name_contains.lower()
    out = []
    for f in files:
        if f.size < min_size:
            continue
        if max_size is not None and f.size > max_size:
            continue
        if category and category != "Tümü" and categorize(os.path.basename(f.path)) != category:
            continue
        if needle and needle not in f.path.lower():
            continue
        out.append(f)
    return out


def sort_files(files: list[FileEntry], key: str = "size", descending: bool = True) -> list[FileEntry]:
    keys = {
        "size": lambda f: f.size,
        "name": lambda f: os.path.basename(f.path).lower(),
        "path": lambda f: os.path.dirname(f.path).lower(),
        "mtime": lambda f: f.mtime,
    }
    return sorted(files, key=keys[key], reverse=descending)
