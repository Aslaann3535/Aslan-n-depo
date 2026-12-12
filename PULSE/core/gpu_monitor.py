"""GPU ölçümü.

Desteklenen kaynaklar (hepsi gerçek veri; yoksa None + açıklama):
  * NVIDIA : NVML (nvidia-ml-py / pynvml, sürücüyle gelen nvml.dll). Yedek: nvidia-smi.
             Kullanım, VRAM, sıcaklık, çekirdek/bellek frekansı, güç, fan.
  * AMD / Intel / diğer (Windows): "GPU Engine" ve "GPU Adapter Memory" performans sayaçları
             (WDDM 2.0+, Görev Yöneticisi ile aynı kaynak) -> kullanım ve VRAM kullanımı.
             Toplam VRAM kayıt defterinden (HardwareInformation.qwMemorySize).
             Sıcaklık/frekans: yalnızca LibreHardwareMonitor çalışıyorsa; yoksa "desteklenmiyor".
             AMD ADL/ADLX ve Intel IGCL için resmi Python bağlayıcısı yoktur; bu sürümde kullanılmaz.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from typing import Any, Optional

from .logger import get_logger
from .util import IS_WINDOWS, as_list, run_powershell_json

log = get_logger("gpu")

try:  # NVIDIA NVML
    import pynvml  # nvidia-ml-py paketi bu adla içe aktarılır
except Exception:  # paket yok
    pynvml = None  # type: ignore[assignment]


def _blank(name: str, vendor: str, source: str) -> dict[str, Any]:
    return {"name": name, "vendor": vendor, "source": source, "driver": None,
            "util": None, "vram_used": None, "vram_total": None, "temp": None,
            "core_clock": None, "mem_clock": None, "power_w": None, "fan_percent": None,
            "unsupported": []}


def vendor_of(name: str) -> str:
    n = name.lower()
    if "nvidia" in n or "geforce" in n or "quadro" in n or "rtx" in n:
        return "NVIDIA"
    if "amd" in n or "radeon" in n or "ati " in n:
        return "AMD"
    if "intel" in n:
        return "Intel"
    return "Diğer"


# ------------------------------------------------------------------- NVIDIA
class NvmlBackend:
    def __init__(self) -> None:
        pynvml.nvmlInit()
        self.count = pynvml.nvmlDeviceGetCount()
        try:
            d = pynvml.nvmlSystemGetDriverVersion()
            self.driver = d.decode() if isinstance(d, bytes) else str(d)
        except Exception:
            self.driver = None

    @staticmethod
    def _try(fn, *a):
        try:
            return fn(*a)
        except Exception:
            return None

    def sample(self) -> list[dict[str, Any]]:
        out = []
        for i in range(self.count):
            h = pynvml.nvmlDeviceGetHandleByIndex(i)
            name = self._try(pynvml.nvmlDeviceGetName, h) or f"NVIDIA GPU {i}"
            name = name.decode() if isinstance(name, bytes) else str(name)
            g = _blank(name, "NVIDIA", "NVML")
            g["driver"] = self.driver
            u = self._try(pynvml.nvmlDeviceGetUtilizationRates, h)
            g["util"] = float(u.gpu) if u else None
            m = self._try(pynvml.nvmlDeviceGetMemoryInfo, h)
            if m:
                g["vram_used"], g["vram_total"] = int(m.used), int(m.total)
            t = self._try(pynvml.nvmlDeviceGetTemperature, h, pynvml.NVML_TEMPERATURE_GPU)
            g["temp"] = float(t) if t is not None else None
            c = self._try(pynvml.nvmlDeviceGetClockInfo, h, pynvml.NVML_CLOCK_GRAPHICS)
            g["core_clock"] = float(c) if c is not None else None
            mc = self._try(pynvml.nvmlDeviceGetClockInfo, h, pynvml.NVML_CLOCK_MEM)
            g["mem_clock"] = float(mc) if mc is not None else None
            p = self._try(pynvml.nvmlDeviceGetPowerUsage, h)
            g["power_w"] = p / 1000.0 if p is not None else None
            f = self._try(pynvml.nvmlDeviceGetFanSpeed, h)
            g["fan_percent"] = float(f) if f is not None else None
            for key, label in (("temp", "sıcaklık"), ("core_clock", "çekirdek frekansı"),
                               ("mem_clock", "bellek frekansı"), ("power_w", "güç"),
                               ("fan_percent", "fan")):
                if g[key] is None:
                    g["unsupported"].append(f"{label}: bu kart/sürücü NVML üzerinden sunmuyor")
            out.append(g)
        return out

    def shutdown(self) -> None:
        try:
            pynvml.nvmlShutdown()
        except Exception:
            pass


_SMI_FIELDS = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,clocks.gr,clocks.mem,power.draw,fan.speed,driver_version"


def parse_nvidia_smi(text: str) -> list[dict[str, Any]]:
    """`nvidia-smi --format=csv,noheader,nounits` çıktısını çözümler (NVML yoksa yedek)."""
    def num(s: str) -> Optional[float]:
        try:
            return float(s)
        except ValueError:
            return None  # "[N/A]" vb.

    gpus = []
    for line in text.strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) < 10:
            continue
        g = _blank(p[0], "NVIDIA", "nvidia-smi")
        g["util"] = num(p[1])
        used, total = num(p[2]), num(p[3])
        g["vram_used"] = int(used * 1024 * 1024) if used is not None else None
        g["vram_total"] = int(total * 1024 * 1024) if total is not None else None
        g["temp"], g["core_clock"], g["mem_clock"] = num(p[4]), num(p[5]), num(p[6])
        g["power_w"], g["fan_percent"], g["driver"] = num(p[7]), num(p[8]), p[9]
        gpus.append(g)
    return gpus


def _nvidia_smi() -> list[dict[str, Any]]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        r = subprocess.run([exe, f"--query-gpu={_SMI_FIELDS}", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=8,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return parse_nvidia_smi(r.stdout) if r.returncode == 0 else []
    except (subprocess.TimeoutExpired, OSError):
        return []


# ---------------------------------------------------- Windows perf sayaçları
_LUID = re.compile(r"luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)")
_ENGTYPE = re.compile(r"engtype_(\w+)")

_COUNTER_SCRIPT = r"""
$e=(Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction Stop).CounterSamples|Select-Object InstanceName,CookedValue
$m=(Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples|Select-Object InstanceName,CookedValue
@{engine=@($e);memory=@($m)}|ConvertTo-Json -Depth 4 -Compress
"""

_ADAPTER_SCRIPT = r"""
$cls='HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11cd-bfc1-08002be10318}'
$reg=@{}
Get-ChildItem $cls -ErrorAction SilentlyContinue|ForEach-Object{
  $p=Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
  if($p.DriverDesc){$reg[$p.DriverDesc]=$p.'HardwareInformation.qwMemorySize'}
}
$v=Get-CimInstance Win32_VideoController|ForEach-Object{
  [pscustomobject]@{Name=$_.Name;Driver=$_.DriverVersion;AdapterRAM=$_.AdapterRAM;RegVram=$reg[$_.Name]}}
@($v)|ConvertTo-Json -Compress
"""


def parse_gpu_counters(data: dict) -> tuple[dict[str, float], dict[str, int]]:
    """GPU Engine / Adapter Memory örneklerinden {luid: kullanım%} ve {luid: ayrılmış bellek B}."""
    per_luid_type: dict[str, dict[str, float]] = {}
    for row in as_list(data.get("engine")):
        inst = row.get("InstanceName", "")
        ml, mt = _LUID.search(inst), _ENGTYPE.search(inst)
        if not ml or not mt:
            continue
        d = per_luid_type.setdefault(ml.group(1), {})
        d[mt.group(1)] = d.get(mt.group(1), 0.0) + float(row.get("CookedValue") or 0.0)
    util = {luid: min(100.0, max(types.values())) for luid, types in per_luid_type.items() if types}
    mem: dict[str, int] = {}
    for row in as_list(data.get("memory")):
        ml = _LUID.search(row.get("InstanceName", ""))
        if ml:
            mem[ml.group(1)] = mem.get(ml.group(1), 0) + int(row.get("CookedValue") or 0)
    return util, mem


class GpuMonitor:
    def __init__(self) -> None:
        self.nvml: Optional[NvmlBackend] = None
        if pynvml is not None:
            try:
                self.nvml = NvmlBackend()
                log.info("NVML başlatıldı: %d GPU", self.nvml.count)
            except Exception as e:
                log.info("NVML kullanılamıyor: %s", e)
        self.other_adapters: list[dict[str, Any]] = []  # NVIDIA dışı (WMI)
        self._enumerate_windows_adapters()

    def _enumerate_windows_adapters(self) -> None:
        if not IS_WINDOWS:
            return
        rows = as_list(run_powershell_json(_ADAPTER_SCRIPT, timeout=25))
        for r in rows:
            name = str(r.get("Name") or "")
            if not name or "basic render" in name.lower() or "remote display" in name.lower():
                continue
            if vendor_of(name) == "NVIDIA" and (self.nvml or shutil.which("nvidia-smi")):
                continue
            g = _blank(name, vendor_of(name), "Windows GPU sayaçları")
            g["driver"] = r.get("Driver")
            total = r.get("RegVram")
            if isinstance(total, list):  # bazı sürücüler bayt dizisi döndürür
                total = int.from_bytes(bytes(total), "little")
            if not total:
                ar = r.get("AdapterRAM")
                total = int(ar) if ar and int(ar) < 0xFFFFFFFF else None  # 4 GB'ta taşar -> güvenme
            g["vram_total"] = int(total) if total else None
            self.other_adapters.append(g)

    def sample(self, sensors: Optional[list[dict]] = None) -> dict[str, Any]:
        gpus: list[dict[str, Any]] = []
        notes: list[str] = []
        if self.nvml:
            gpus.extend(self.nvml.sample())
        else:
            gpus.extend(_nvidia_smi())
        if self.other_adapters:
            notes.extend(self._sample_other(gpus, sensors or []))
        if not gpus:
            notes.append("Ölçülebilir GPU bulunamadı"
                         + ("" if IS_WINDOWS else " (bu platformda yalnızca NVIDIA desteklenir)") + ".")
        return {"gpus": gpus, "notes": notes}

    def _sample_other(self, gpus: list[dict[str, Any]], sensors: list[dict]) -> list[str]:
        notes: list[str] = []
        data = run_powershell_json(_COUNTER_SCRIPT, timeout=15)
        util: dict[str, float] = {}
        mem: dict[str, int] = {}
        if isinstance(data, dict):
            util, mem = parse_gpu_counters(data)
        others = [dict(g, unsupported=list(g["unsupported"])) for g in self.other_adapters]
        if len(others) == 1 and not (self.nvml or gpus):
            if util:
                luid = max(util, key=lambda k: (mem.get(k, 0), util[k]))
                others[0]["util"] = util[luid]
                if luid in mem:
                    others[0]["vram_used"] = mem[luid]
            else:
                others[0]["unsupported"].append("kullanım: GPU performans sayaçları okunamadı")
        else:
            for g in others:
                g["unsupported"].append("kullanım/VRAM: birden fazla GPU olduğundan sayaç-adaptör "
                                        "eşleştirmesi güvenilir yapılamıyor")
        gl = [s for s in sensors if "/gpu" in s.get("identifier", "").lower()
              and ("amd" in s["identifier"].lower() or "intel" in s["identifier"].lower())]
        for g in others:
            for s in gl:
                if s.get("value") is None:
                    continue
                if s["type"] == "Temperature" and "core" in s["name"].lower():
                    g["temp"] = float(s["value"])
                elif s["type"] == "Clock" and "core" in s["name"].lower():
                    g["core_clock"] = float(s["value"])
                elif s["type"] == "Clock" and "memory" in s["name"].lower():
                    g["mem_clock"] = float(s["value"])
            for key, label in (("temp", "sıcaklık"), ("core_clock", "çekirdek frekansı"),
                               ("mem_clock", "bellek frekansı")):
                if g[key] is None:
                    g["unsupported"].append(
                        f"{label}: {g['vendor']} için Windows'ta standart API yok "
                        "(LibreHardwareMonitor çalışıyorsa okunur)")
            g["unsupported"].append("güç/fan: desteklenmiyor")
            gpus.append(g)
        return notes

    def shutdown(self) -> None:
        if self.nvml:
            self.nvml.shutdown()
