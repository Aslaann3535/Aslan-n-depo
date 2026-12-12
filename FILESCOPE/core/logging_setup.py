"""Dosya günlüğü: hatalar logs/filescope.log içine yazılır."""
from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

_configured = False


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> Path:
    """Kök logger'ı döner dosya işleyicisiyle yapılandırır; log dosyası yolunu döndürür."""
    global _configured
    from config import logs_dir

    log_dir = Path(log_dir) if log_dir else logs_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "filescope.log"
    root = logging.getLogger()
    if not _configured:
        handler = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        handler.set_name("filescope-file")
        root.addHandler(handler)
        root.setLevel(level)
        _install_excepthooks()
        _configured = True
    return log_file


def _install_excepthooks() -> None:
    log = logging.getLogger("filescope.crash")

    def hook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        log.critical("Yakalanmayan hata", exc_info=(exc_type, exc, tb))

    def thread_hook(args):
        log.critical("İş parçacığında yakalanmayan hata (%s)", args.thread.name if args.thread else "?",
                     exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = hook
    threading.excepthook = thread_hook
