"""Sürüm bilgisi, veri yolları ve kalıcı kullanıcı ayarları (JSON)."""
from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

APP_NAME = "FILESCOPE"
APP_VERSION = "1.0.0"
PROJECT_ROOT = Path(__file__).resolve().parent.parent

log = logging.getLogger(__name__)


def app_home() -> Path:
    """Veri/log klasörlerinin üst dizini.

    Öncelik: FILESCOPE_HOME ortam değişkeni -> (EXE ise) %LOCALAPPDATA%\\FILESCOPE
    -> proje klasörü.
    """
    env = os.environ.get("FILESCOPE_HOME")
    if env:
        return Path(env)
    if getattr(sys, "frozen", False):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(base) / APP_NAME
    return PROJECT_ROOT


def data_dir() -> Path:
    return app_home() / "data"


def logs_dir() -> Path:
    return app_home() / "logs"


def settings_path() -> Path:
    return data_dir() / "settings.json"


def database_path() -> Path:
    return data_dir() / "filescope.db"


def ensure_dirs() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    logs_dir().mkdir(parents=True, exist_ok=True)


@dataclass
class Settings:
    """Kullanıcı ayarları. Bilinmeyen/eksik anahtarlar yüklemede güvenle yok sayılır."""

    theme: str = "graphite"          # graphite | black | light
    language: str = "tr"             # tr | en
    default_scan_folder: str = field(default_factory=lambda: str(Path.home()))
    excluded_folders: list = field(default_factory=list)
    skip_system_folders: bool = True   # $Recycle.Bin, System Volume Information, /proc ...
    skip_hidden: bool = False
    top_files_limit: int = 5000        # taramada RAM'de tutulan en büyük dosya sayısı
    min_duplicate_size_kb: int = 100   # yinelenen aramada alt boyut sınırı
    save_scans: bool = True            # tamamlanan taramaları geçmişe kaydet
    allow_delete: bool = False         # silme varsayılan olarak KAPALI

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or settings_path()
        s = cls()
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("ayar dosyası bir nesne değil")
        except FileNotFoundError:
            return s
        except (OSError, ValueError) as exc:
            log.warning("Ayar dosyası okunamadı (%s); varsayılanlar kullanılıyor.", exc)
            try:  # bozuk dosyayı sakla
                Path(path).replace(Path(path).with_suffix(".json.bad"))
            except OSError:
                pass
            return s
        known = {f.name: f for f in fields(cls)}
        for key, value in raw.items():
            f = known.get(key)
            if f is None:
                continue
            default = getattr(s, key)
            if isinstance(default, bool) and isinstance(value, bool):
                setattr(s, key, value)
            elif isinstance(default, int) and not isinstance(default, bool) and isinstance(value, int) \
                    and not isinstance(value, bool):
                setattr(s, key, value)
            elif isinstance(default, str) and isinstance(value, str):
                setattr(s, key, value)
            elif isinstance(default, list) and isinstance(value, list):
                setattr(s, key, [str(v) for v in value])
        s.top_files_limit = max(100, min(s.top_files_limit, 200_000))
        s.min_duplicate_size_kb = max(0, s.min_duplicate_size_kb)
        return s

    def save(self, path: Path | None = None) -> None:
        path = Path(path or settings_path())
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)  # atomik yazma
