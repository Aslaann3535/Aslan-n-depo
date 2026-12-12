"""İşlem listesi ve güvenli işlem sonlandırma."""
from __future__ import annotations

import os
from typing import Any, Optional

import psutil

from .logger import get_logger
from .util import IS_WINDOWS, is_admin

log = get_logger("proc")

# Sonlandırılması sistemi çökertebilecek / güvenlik açısından kritik işlemler.
CRITICAL_NAMES = {
    "system", "system idle process", "registry", "memory compression", "secure system",
    "system interrupts", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
    "services.exe", "lsass.exe", "lsm.exe", "svchost.exe", "dwm.exe", "fontdrvhost.exe",
    "sihost.exe", "ntoskrnl.exe", "msmpeng.exe", "securityhealthservice.exe",
    "init", "systemd", "kthreadd",
}
# Sonlandırılabilir ama uyarı gerektirenler.
WARN_NAMES = {"explorer.exe": "Masaüstü/görev çubuğu kapanır (Görev Yöneticisi'nden yeniden başlatılabilir).",
              "taskmgr.exe": "Görev Yöneticisi kapanır.",
              "python.exe": "Başka Python programları da kapanabilir.",
              "pythonw.exe": "Başka Python programları da kapanabilir."}


def protected_reason(pid: int, name: str, username: Optional[str]) -> Optional[str]:
    """Sonlandırma engelleniyorsa nedenini döndürür; serbestse None."""
    if pid in (0, 4) or (not IS_WINDOWS and pid == 1):
        return "Çekirdek/sistem işlemi"
    if pid == os.getpid():
        return "PULSE'un kendisi"
    try:
        if pid == os.getppid():
            return "PULSE'u başlatan üst işlem"
    except OSError:
        pass
    if name.lower() in CRITICAL_NAMES:
        return "Kritik Windows/sistem işlemi"
    if username:
        u = username.upper()
        if u.startswith("NT AUTHORITY") or u.endswith("\\SYSTEM") or u == "SYSTEM":
            return "Sistem hesabı altında çalışıyor"
    return None


class ProcessManager:
    def __init__(self) -> None:
        self._users: dict[tuple[int, float], str] = {}
        self._ncpu = psutil.cpu_count(logical=True) or 1
        for p in psutil.process_iter():  # cpu_percent için ilk referans
            try:
                p.cpu_percent(None)
            except psutil.Error:
                pass

    def snapshot(self) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        total_threads = 0
        live_keys = set()
        attrs = ["pid", "name", "cpu_percent", "memory_info", "num_threads", "status", "create_time"]
        for p in psutil.process_iter(attrs, ad_value=None):
            i = p.info
            pid = i["pid"]
            ct = i.get("create_time") or 0.0
            key = (pid, ct)
            live_keys.add(key)
            user = self._users.get(key)
            if user is None:
                try:
                    user = p.username()
                except (psutil.Error, KeyError, OSError):
                    user = ""
                self._users[key] = user
            name = i.get("name") or f"pid {pid}"
            mi = i.get("memory_info")
            nt = i.get("num_threads") or 0
            total_threads += nt
            rows.append({
                "pid": pid, "name": name,
                "cpu": (i.get("cpu_percent") or 0.0) / self._ncpu,  # toplam CPU yüzdesine normalize
                "rss": mi.rss if mi else 0, "threads": nt,
                "status": i.get("status") or "", "user": user,
                "protected": protected_reason(pid, name, user),
            })
        for k in [k for k in self._users if k not in live_keys]:
            del self._users[k]
        return rows, {"process_count": len(rows), "thread_count": total_threads}

    @staticmethod
    def check_terminate(pid: int) -> tuple[bool, str]:
        """(izin_var, açıklama). Arayüz onay kutusunu bundan sonra gösterir."""
        try:
            p = psutil.Process(pid)
            name, user = p.name(), None
            try:
                user = p.username()
            except psutil.Error:
                pass
        except psutil.NoSuchProcess:
            return False, "İşlem artık çalışmıyor."
        except psutil.AccessDenied:
            return False, "Bu işleme erişim reddedildi (yönetici izni gerekebilir)."
        reason = protected_reason(pid, name, user)
        if reason:
            return False, f"Engellendi: {reason}."
        return True, WARN_NAMES.get(name.lower(), "")

    @staticmethod
    def terminate(pid: int, force: bool = False, timeout: float = 3.0) -> tuple[bool, str]:
        """İşlemi sonlandırır. Yalnızca arayüzde kullanıcı onayladıktan sonra çağrılmalıdır."""
        ok, msg = ProcessManager.check_terminate(pid)
        if not ok:
            log.warning("Sonlandırma engellendi pid=%s: %s", pid, msg)
            return False, msg
        try:
            p = psutil.Process(pid)
            name = p.name()
            p.kill() if force else p.terminate()
            try:
                p.wait(timeout)
            except psutil.TimeoutExpired:
                return False, f"{name} ({pid}) henüz kapanmadı."
            log.warning("İŞLEM SONLANDIRILDI (kullanıcı onayıyla): %s pid=%s force=%s", name, pid, force)
            return True, f"{name} ({pid}) sonlandırıldı."
        except psutil.NoSuchProcess:
            return True, "İşlem zaten kapanmış."
        except psutil.AccessDenied:
            hint = "" if is_admin() else " PULSE'u yönetici olarak çalıştırmayı deneyin."
            log.error("Erişim reddedildi pid=%s", pid)
            return False, "Erişim reddedildi." + hint
        except psutil.Error as e:
            log.exception("Sonlandırma hatası pid=%s", pid)
            return False, f"Hata: {e}"
