"""Sıcaklık/sensör okuma.

Windows, CPU/GPU sıcaklığını standart bir API ile sunmaz. Gerçek veri veren kaynaklar:
  1. LibreHardwareMonitor / OpenHardwareMonitor çalışıyorsa WMI sensör ağacı
     (root\\LibreHardwareMonitor, root\\OpenHardwareMonitor) -> CPU, GPU (AMD/Intel dahil)
  2. ACPI ısı bölgesi (MSAcpi_ThermalZoneTemperature) -> çoğu cihazda yönetici izni ister,
     bazı anakartlarda hiç yoktur.
  3. psutil.sensors_temperatures (Windows'ta yok; Linux'ta var)
Hiçbiri yoksa değer None döner ve arayüz "desteklenmiyor" yazar. Sahte değer üretilmez.
"""
from __future__ import annotations

from typing import Any, Optional

import psutil

from .logger import get_logger
from .util import IS_WINDOWS, as_list, run_powershell_json

log = get_logger("sensors")

_PS_SCRIPT = r"""
$out=@{lhm=@();acpi=@()}
foreach($ns in 'root/LibreHardwareMonitor','root/OpenHardwareMonitor'){
  try{
    $s=Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction Stop |
       Where-Object {$_.SensorType -in 'Temperature','Clock','Load','Fan','Power'} |
       Select-Object Name,Identifier,SensorType,Value
    if($s){$out.lhm=@($s);$out.lhm_ns=$ns;break}
  }catch{}
}
try{
  $out.acpi=@(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop |
    Select-Object InstanceName,CurrentTemperature)
}catch{}
$out|ConvertTo-Json -Depth 4 -Compress
"""


def pick_cpu_temp(sensors: list[dict]) -> Optional[float]:
    """Sensör listesinden en anlamlı CPU sıcaklığını seçer."""
    temps = [s for s in sensors
             if s.get("type") == "Temperature" and s.get("value") is not None
             and "/cpu" in s.get("identifier", "").lower().replace("intelcpu", "/cpu").replace("amdcpu", "/cpu")]
    if not temps:
        return None
    for key in ("package", "tctl", "core (max)", "cpu total"):
        for s in temps:
            if key in s["name"].lower():
                return float(s["value"])
    return max(float(s["value"]) for s in temps)


def pick_gpu_temp(sensors: list[dict]) -> Optional[float]:
    temps = [s for s in sensors if s.get("type") == "Temperature" and s.get("value") is not None
             and "/gpu" in s.get("identifier", "").lower()]
    if not temps:
        return None
    for s in temps:
        if "core" in s["name"].lower():
            return float(s["value"])
    return float(temps[0]["value"])


def read_sensors() -> dict[str, Any]:
    """Tüm erişilebilir sensörleri okur. Anahtarlar: cpu_temp, gpu_temp, sensors, source, notes."""
    res: dict[str, Any] = {"cpu_temp": None, "gpu_temp": None, "sensors": [], "source": None, "notes": []}

    if hasattr(psutil, "sensors_temperatures"):
        try:
            for chip, entries in psutil.sensors_temperatures().items():
                for e in entries:
                    res["sensors"].append({"name": f"{chip} {e.label or ''}".strip(),
                                           "identifier": f"/cpu/{chip}", "type": "Temperature",
                                           "value": e.current})
            if res["sensors"]:
                res["source"] = "psutil"
        except Exception:
            log.exception("psutil sıcaklık okunamadı")

    if IS_WINDOWS:
        data = run_powershell_json(_PS_SCRIPT, timeout=15)
        if isinstance(data, dict):
            lhm = as_list(data.get("lhm"))
            if lhm:
                res["source"] = data.get("lhm_ns", "LibreHardwareMonitor").split("/")[-1]
                for s in lhm:
                    res["sensors"].append({"name": s.get("Name", ""), "identifier": s.get("Identifier", ""),
                                           "type": s.get("SensorType", ""), "value": s.get("Value")})
            elif as_list(data.get("acpi")):
                res["source"] = "ACPI ThermalZone"
                for z in as_list(data["acpi"]):
                    ct = z.get("CurrentTemperature")
                    if ct:
                        res["sensors"].append({"name": str(z.get("InstanceName", "ACPI")),
                                               "identifier": "/cpu/acpi", "type": "Temperature",
                                               "value": round(ct / 10.0 - 273.15, 1)})
                res["notes"].append("ACPI ısı bölgesi gerçek CPU çekirdek sıcaklığı olmayabilir.")
        if not res["sensors"]:
            res["notes"].append(
                "Sıcaklık sensörü okunamadı. Windows CPU/GPU sıcaklığını doğrudan sunmaz. "
                "LibreHardwareMonitor'u yönetici olarak çalıştırırsanız PULSE sensörleri okuyabilir.")

    res["cpu_temp"] = pick_cpu_temp(res["sensors"])
    res["gpu_temp"] = pick_gpu_temp(res["sensors"])
    return res
