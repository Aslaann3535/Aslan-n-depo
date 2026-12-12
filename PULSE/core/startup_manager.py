"""Windows başlangıç uygulamaları.

Kaynaklar: Run kayıt defteri anahtarları (HKCU, HKLM, HKLM\\WOW6432Node) ve Başlangıç klasörleri.
Etkinleştirme/devre dışı bırakma, Görev Yöneticisi'nin kullandığı StartupApproved mekanizmasıyla
yapılır: kayıt silinmez, yalnızca "onaylı" bayrağı değişir (geri alınabilir).
HKLM ve ortak Başlangıç klasörü girdileri için YÖNETİCİ izni gerekir.
"""
from __future__ import annotations

import os
import struct
import time
from dataclasses import dataclass
from typing import Optional

from .logger import get_logger
from .util import IS_WINDOWS, is_admin

log = get_logger("startup")

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_RUN = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
APPROVED_RUN32 = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32"
APPROVED_FOLDER = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"


@dataclass
class StartupEntry:
    name: str
    command: str
    location: str          # "HKCU Run", "HKLM Run", "HKLM Run (32-bit)", "Başlangıç klasörü (kullanıcı/ortak)"
    kind: str              # "run" | "folder"
    hive: str              # "HKCU" | "HKLM"
    enabled: bool
    needs_admin: bool
    approved_key: str = ""

    @property
    def id(self) -> str:
        return f"{self.location}|{self.name}"


def is_enabled_from_approved(data: Optional[bytes]) -> bool:
    """StartupApproved değeri: ilk bayt çift (02/06) = etkin, tek (03/07) = devre dışı. Değer yoksa etkin."""
    if not data:
        return True
    return data[0] % 2 == 0


def make_approved_value(enabled: bool) -> bytes:
    """12 baytlık StartupApproved değeri. Devre dışı değerde FILETIME damgası bulunur."""
    if enabled:
        return b"\x02" + b"\x00" * 11
    ft = int((time.time() + 11644473600) * 10_000_000)
    return b"\x03\x00\x00\x00" + struct.pack("<Q", ft)


def _folders() -> list[tuple[str, str, str, bool]]:
    out = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        out.append((os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup"),
                    "Başlangıç klasörü (kullanıcı)", "HKCU", False))
    pdata = os.environ.get("PROGRAMDATA")
    if pdata:
        out.append((os.path.join(pdata, r"Microsoft\Windows\Start Menu\Programs\StartUp"),
                    "Başlangıç klasörü (ortak)", "HKLM", True))
    return out


class StartupManager:
    supported = IS_WINDOWS

    def __init__(self) -> None:
        self.hives = {}
        if IS_WINDOWS:
            import winreg
            self.winreg = winreg
            self.hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}

    # ----------------------------------------------------------- okuma
    def _approved(self, hive: str, subkey: str, name: str) -> bool:
        wr = self.winreg
        try:
            with wr.OpenKey(self.hives[hive], subkey) as k:
                data, _ = wr.QueryValueEx(k, name)
                return is_enabled_from_approved(bytes(data))
        except OSError:
            return True

    def list_entries(self) -> list[StartupEntry]:
        if not IS_WINDOWS:
            return []
        wr = self.winreg
        entries: list[StartupEntry] = []
        sources = [("HKCU", RUN_KEY, 0, "HKCU Run", APPROVED_RUN, False),
                   ("HKLM", RUN_KEY, wr.KEY_WOW64_64KEY, "HKLM Run", APPROVED_RUN, True),
                   ("HKLM", RUN_KEY, wr.KEY_WOW64_32KEY, "HKLM Run (32-bit)", APPROVED_RUN32, True)]
        for hive, sub, wow, label, approved, admin in sources:
            try:
                with wr.OpenKey(self.hives[hive], sub, 0, wr.KEY_READ | wow) as k:
                    i = 0
                    while True:
                        try:
                            name, val, _ = wr.EnumValue(k, i)
                        except OSError:
                            break
                        i += 1
                        entries.append(StartupEntry(name, str(val), label, "run", hive,
                                                    self._approved(hive, approved, name), admin, approved))
            except OSError as e:
                log.info("%s okunamadı: %s", label, e)
        for path, label, hive, admin in _folders():
            try:
                for f in sorted(os.listdir(path)):
                    if f.lower() == "desktop.ini":
                        continue
                    entries.append(StartupEntry(f, os.path.join(path, f), label, "folder", hive,
                                                self._approved(hive, APPROVED_FOLDER, f), admin,
                                                APPROVED_FOLDER))
            except OSError:
                pass
        return entries

    # --------------------------------------------------------- değişiklik
    def set_enabled(self, entry: StartupEntry, enabled: bool) -> tuple[bool, str]:
        """Yalnızca arayüzde kullanıcı onayladıktan sonra çağrılır."""
        if not IS_WINDOWS:
            return False, "Bu özellik yalnızca Windows'ta çalışır."
        if entry.needs_admin and not is_admin():
            msg = "Bu girdi tüm kullanıcıları etkiler; değiştirmek için PULSE'u yönetici olarak çalıştırın."
            log.warning("Yönetici izni gerekli: %s", entry.id)
            return False, msg
        wr = self.winreg
        try:
            with wr.CreateKeyEx(self.hives[entry.hive], entry.approved_key, 0,
                                wr.KEY_SET_VALUE | wr.KEY_READ) as k:
                wr.SetValueEx(k, entry.name, 0, wr.REG_BINARY, make_approved_value(enabled))
        except OSError as e:
            log.exception("Başlangıç değişikliği başarısız: %s", entry.id)
            return False, f"Kayıt defterine yazılamadı: {e}"
        log.warning("BAŞLANGIÇ DEĞİŞTİ (kullanıcı onayıyla): %s -> %s", entry.id,
                    "etkin" if enabled else "devre dışı")
        return True, f"'{entry.name}' {'etkinleştirildi' if enabled else 'devre dışı bırakıldı'}."
