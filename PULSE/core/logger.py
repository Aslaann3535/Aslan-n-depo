"""Dosyaya dönen log + yakalanmayan hataların kaydı."""
from __future__ import annotations

import logging
import os
import sys
import threading
from logging.handlers import RotatingFileHandler

from .paths import logs_dir

_configured = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _configured
    log = logging.getLogger("pulse")
    if _configured:
        return log
    log.setLevel(level)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(threadName)s %(name)s: %(message)s")
    try:
        fh = RotatingFileHandler(os.path.join(logs_dir(), "pulse.log"),
                                 maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        log.addHandler(fh)
    except OSError:
        pass
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    log.addHandler(sh)

    def _excepthook(exc_type, exc, tb):
        log.critical("Yakalanmayan hata", exc_info=(exc_type, exc, tb))

    def _thread_hook(args):
        log.critical("Thread hatası: %s", args.thread,
                     exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
    _configured = True
    log.info("PULSE log başlatıldı")
    return log


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"pulse.{name}")
