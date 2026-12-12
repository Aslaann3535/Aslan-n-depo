"""Sistem bilgisi: işletim sistemi, CPU, anakart, BIOS, RAM, GPU.

Windows'ta tek bir PowerShell/CIM çağrısıyla okunur. Okunamayan alan None döner.
Windows dışında (geliştirme/test) /sys/class/dmi ve platform modülü kullanılır.
"""
from __future__ import annotations

import os
import platform
import time
from typing import Any, Optional

import psutil

from .cpu_monitor import cpu_model
from .util import IS_WINDOWS, as_list, fmt_bytes, run_powershell_json, windows_version_string

_PS = r"""
function J($x){ if($x){ @($x) } else { @() } }
$os=Get-CimInstance Win32_OperatingSystem|Select-Object Caption,Version,BuildNumber,OSArchitecture,InstallDate,LastBootUpTime
$cs=Get-CimInstance Win32_ComputerSystem|Select-Object Manufacturer,Model,TotalPhysicalMemory,Name
$bb=Get-CimInstance Win32_BaseBoard|Select-Object Manufacturer,Product,Version,SerialNumber
$bios=Get-CimInstance Win32_BIOS|Select-Object Manufacturer,SMBIOSBIOSVersion,ReleaseDate,Version
$cpu=Get-CimInstance Win32_Processor|Select-Object Name,Manufacturer,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed,L2CacheSize,L3CacheSize,SocketDesignation
$mem=Get-CimInstance Win32_PhysicalMemory|Select-Object BankLabel,Capacity,Speed,ConfiguredClockSpeed,Manufacturer,PartNumber,SMBIOSMemoryType
$gpu=Get-CimInstance Win32_VideoController|Select-Object Name,DriverVersion,DriverDate,VideoProcessor,CurrentHorizontalResolution,CurrentVerticalResolution,CurrentRefreshRate
@{os=$os;cs=$cs;bb=$bb;bios=$bios;cpu=(J $cpu);mem=(J $mem);gpu=(J $gpu)}|ConvertTo-Json -Depth 4 -Compress
"""

_DMI = "/sys/class/dmi/id/"


def _dmi(name: str) -> Optional[str]:
    try:
        with open(_DMI + name, encoding="utf-8") as f:
            v = f.read().strip()
            return v or None
    except OSError:
        return None


def _cim_date(v: Any) -> Optional[str]:
    """PowerShell JSON tarihleri '/Date(ms)/' biçiminde ya da ISO olarak verebilir."""
    if v is None:
        return None
    s = str(v)
    if s.startswith("/Date("):
        try:
            ms = int(s[6:s.index(")")].split("+")[0].split("-")[0])
            return time.strftime("%Y-%m-%d", time.localtime(ms / 1000))
        except ValueError:
            return s
    return s[:10] if len(s) >= 10 and s[4] == "-" else s


def collect_system_info() -> dict[str, Any]:
    """Bölümlere ayrılmış sözlük: {bölüm_adı: [(etiket, değer|None), ...]}."""
    sections: dict[str, list[tuple[str, Any]]] = {}
    vm = psutil.virtual_memory()
    boot = psutil.boot_time()

    if IS_WINDOWS:
        d = run_powershell_json(_PS, timeout=40)
        if isinstance(d, dict):
            return _from_windows(d, vm, boot)

    # Yedek / diğer platformlar
    sections["İşletim Sistemi"] = [
        ("Sürüm", windows_version_string()), ("Mimari", platform.machine()),
        ("Bilgisayar adı", platform.node()),
        ("Açılış zamanı", time.strftime("%Y-%m-%d %H:%M", time.localtime(boot)))]
    sections["İşlemci"] = [("Model", cpu_model()), ("Fiziksel çekirdek", psutil.cpu_count(logical=False)),
                           ("Mantıksal işlemci", psutil.cpu_count(logical=True))]
    sections["Anakart"] = [("Üretici", _dmi("board_vendor")), ("Model", _dmi("board_name")),
                           ("Sürüm", _dmi("board_version"))]
    sections["BIOS"] = [("Üretici", _dmi("bios_vendor")), ("Sürüm", _dmi("bios_version")),
                        ("Tarih", _dmi("bios_date"))]
    sections["Bellek"] = [("Toplam RAM", fmt_bytes(vm.total))]
    sections["Ekran Kartı"] = [("Bilgi", None)]
    return {"sections": sections, "source": "platform/dmi (Windows dışı yedek)"}


def _from_windows(d: dict, vm, boot: float) -> dict[str, Any]:
    os_ = d.get("os") or {}
    cs = d.get("cs") or {}
    bb = d.get("bb") or {}
    bios = d.get("bios") or {}
    s: dict[str, list[tuple[str, Any]]] = {}
    s["İşletim Sistemi"] = [
        ("Sürüm", os_.get("Caption")), ("Sürüm numarası", os_.get("Version")),
        ("Derleme", os_.get("BuildNumber")), ("Mimari", os_.get("OSArchitecture")),
        ("Bilgisayar adı", cs.get("Name")),
        ("Kurulum tarihi", _cim_date(os_.get("InstallDate"))),
        ("Açılış zamanı", time.strftime("%Y-%m-%d %H:%M", time.localtime(boot)))]
    s["Sistem"] = [("Üretici", cs.get("Manufacturer")), ("Model", cs.get("Model"))]
    cpus = as_list(d.get("cpu"))
    if cpus:
        c = cpus[0]
        s["İşlemci"] = [("Model", (c.get("Name") or "").strip()), ("Üretici", c.get("Manufacturer")),
                        ("Soket", c.get("SocketDesignation")),
                        ("Fiziksel çekirdek", sum(int(x.get("NumberOfCores") or 0) for x in cpus)),
                        ("Mantıksal işlemci", sum(int(x.get("NumberOfLogicalProcessors") or 0) for x in cpus)),
                        ("Azami frekans (MHz)", c.get("MaxClockSpeed")),
                        ("L2 önbellek (KB)", c.get("L2CacheSize")), ("L3 önbellek (KB)", c.get("L3CacheSize"))]
    s["Anakart"] = [("Üretici", bb.get("Manufacturer")), ("Model", bb.get("Product")),
                    ("Sürüm", bb.get("Version"))]
    s["BIOS"] = [("Üretici", bios.get("Manufacturer")), ("Sürüm", bios.get("SMBIOSBIOSVersion")),
                 ("Tarih", _cim_date(bios.get("ReleaseDate")))]
    mem = [("Toplam RAM", fmt_bytes(vm.total))]
    for i, m in enumerate(as_list(d.get("mem")), 1):
        speed = m.get("ConfiguredClockSpeed") or m.get("Speed")
        mem.append((f"Modül {i} ({m.get('BankLabel') or '?'})",
                    f"{int(m.get('Capacity') or 0) / 2**30:.0f} GB"
                    + (f" · {speed} MHz" if speed else "")
                    + (f" · {(m.get('Manufacturer') or '').strip()}" if m.get("Manufacturer") else "")
                    + (f" {(m.get('PartNumber') or '').strip()}" if m.get("PartNumber") else "")))
    s["Bellek"] = mem
    gpus = as_list(d.get("gpu"))
    g_rows: list[tuple[str, Any]] = []
    for i, g in enumerate(gpus, 1):
        g_rows.append((f"GPU {i}", g.get("Name")))
        g_rows.append(("  Sürücü sürümü", g.get("DriverVersion")))
        g_rows.append(("  Sürücü tarihi", _cim_date(g.get("DriverDate"))))
        if g.get("CurrentHorizontalResolution"):
            g_rows.append(("  Çözünürlük",
                           f"{g['CurrentHorizontalResolution']}x{g['CurrentVerticalResolution']} @ "
                           f"{g.get('CurrentRefreshRate')} Hz"))
    s["Ekran Kartı"] = g_rows or [("Bilgi", None)]
    return {"sections": s, "source": "Windows CIM/WMI"}
