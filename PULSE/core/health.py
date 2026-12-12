"""Sistem sağlığı: SMART/disk güvenilirliği, sensörler, pil ve gerçek verilere dayalı rapor.

SMART kaynakları: (1) Windows Storage API (Get-PhysicalDisk + Get-StorageReliabilityCounter),
(2) smartmontools'un `smartctl` aracı PATH'te varsa. Bazı değerler (sıcaklık, aşınma, hata sayıları)
yönetici izni, belirli sürücü veya NVMe/SATA tipi gerektirir; erişilemeyenler "erişilemedi" yazılır.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from typing import Any, Optional

import psutil

from .logger import get_logger
from .util import IS_WINDOWS, as_list, fmt_bytes, fmt_duration, is_admin, run_powershell_json

log = get_logger("health")

_SMART_PS = r"""
$d=Get-PhysicalDisk -ErrorAction SilentlyContinue|ForEach-Object{
 $r=$_|Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
 [pscustomobject]@{Name=$_.FriendlyName;Media=[string]$_.MediaType;Bus=[string]$_.BusType;
  Health=[string]$_.HealthStatus;Operational=[string]$_.OperationalStatus;Size=$_.Size;
  Temp=$r.Temperature;TempMax=$r.TemperatureMax;Wear=$r.Wear;PowerOn=$r.PowerOnHours;
  ReadErr=$r.ReadErrorsTotal;WriteErr=$r.WriteErrorsTotal;Starts=$r.StartStopCycleCount}}
@($d)|ConvertTo-Json -Compress
"""


def parse_smartctl(js: dict) -> dict[str, Any]:
    """`smartctl -a -j` çıktısını ortak biçime çevirir."""
    d: dict[str, Any] = {"name": js.get("model_name") or js.get("device", {}).get("name", "?"),
                         "media": None, "bus": js.get("device", {}).get("protocol"),
                         "health": None, "size": (js.get("user_capacity") or {}).get("bytes"),
                         "temp": (js.get("temperature") or {}).get("current"),
                         "wear": None, "power_on_hours": (js.get("power_on_time") or {}).get("hours"),
                         "read_errors": None, "write_errors": None, "reallocated": None, "pending": None,
                         "source": "smartctl"}
    st = js.get("smart_status")
    if st is not None:
        d["health"] = "Healthy" if st.get("passed") else "FAILING"
    nv = js.get("nvme_smart_health_information_log")
    if nv:
        d["wear"] = nv.get("percentage_used")
        d["media_errors"] = nv.get("media_errors")
    for a in (js.get("ata_smart_attributes") or {}).get("table", []):
        raw = (a.get("raw") or {}).get("value")
        if a.get("id") == 5:
            d["reallocated"] = raw
        elif a.get("id") == 197:
            d["pending"] = raw
    return d


def _smartctl_disks() -> list[dict[str, Any]]:
    exe = shutil.which("smartctl")
    if not exe:
        return []
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        scan = subprocess.run([exe, "--scan", "-j"], capture_output=True, text=True, timeout=15,
                              creationflags=flags)
        devs = json.loads(scan.stdout).get("devices", [])
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError):
        return []
    out = []
    for dev in devs:
        try:
            r = subprocess.run([exe, "-a", "-j", dev["name"]], capture_output=True, text=True,
                               timeout=30, creationflags=flags)
            out.append(parse_smartctl(json.loads(r.stdout)))
        except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError, KeyError):
            continue
    return out


def collect_smart() -> tuple[list[dict[str, Any]], list[str]]:
    notes: list[str] = []
    disks: list[dict[str, Any]] = []
    if IS_WINDOWS:
        for r in as_list(run_powershell_json(_SMART_PS, timeout=40)):
            disks.append({"name": r.get("Name"), "media": r.get("Media"), "bus": r.get("Bus"),
                          "health": r.get("Health"), "operational": r.get("Operational"),
                          "size": r.get("Size"), "temp": r.get("Temp"), "wear": r.get("Wear"),
                          "power_on_hours": r.get("PowerOn"), "read_errors": r.get("ReadErr"),
                          "write_errors": r.get("WriteErr"), "source": "Windows Storage API"})
        if disks and not is_admin() and all(d["temp"] is None and d["wear"] is None for d in disks):
            notes.append("Ayrıntılı SMART sayaçları okunamadı; PULSE'u yönetici olarak çalıştırmak "
                         "veya smartmontools (smartctl) kurmak daha fazla veri sağlayabilir.")
    if not disks:
        disks = _smartctl_disks()
    if not disks:
        notes.append("SMART/disk güvenilirlik verisi bu sistemde okunamadı (Windows Storage API veya "
                     "smartctl bulunamadı / izin yok).")
    return disks, notes


def collect_battery() -> Optional[dict[str, Any]]:
    try:
        b = psutil.sensors_battery()
    except Exception:
        return None
    if not b:
        return None
    return {"percent": b.percent, "plugged": b.power_plugged,
            "secs_left": None if b.secsleft in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN)
            else b.secsleft}


def evaluate(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Gerçek ölçümlerden bulgular: [(düzey 'ok'|'warn'|'crit', metin)]."""
    f: list[tuple[str, str]] = []
    for d in data.get("smart", []):
        nm = d.get("name") or "Disk"
        h = (d.get("health") or "").lower()
        if h in ("warning", "unhealthy", "failing", "failed"):
            f.append(("crit", f"{nm}: sağlık durumu '{d['health']}'. Verileri yedekleyin."))
        elif h:
            f.append(("ok", f"{nm}: sağlık durumu '{d['health']}'."))
        t = d.get("temp")
        if isinstance(t, (int, float)) and t >= 60:
            f.append(("warn", f"{nm}: sıcaklık yüksek ({t:.0f} °C)."))
        w = d.get("wear")
        if isinstance(w, (int, float)) and w >= 80:
            f.append(("warn", f"{nm}: aşınma %{w:.0f} (ömrünün sonuna yaklaşıyor)."))
        for key, lab in (("reallocated", "Yeniden atanan sektör"), ("pending", "Bekleyen sektör"),
                         ("read_errors", "Okuma hatası"), ("write_errors", "Yazma hatası"),
                         ("media_errors", "Ortam hatası")):
            v = d.get(key)
            if isinstance(v, (int, float)) and v > 0:
                f.append(("warn", f"{nm}: {lab} = {v:.0f}."))
    s = data.get("sensors") or {}
    ct = s.get("cpu_temp")
    if ct is not None:
        f.append(("crit" if ct >= 95 else "warn" if ct >= 85 else "ok", f"CPU sıcaklığı {ct:.0f} °C."))
    gt = s.get("gpu_temp")
    if gt is not None:
        f.append(("crit" if gt >= 95 else "warn" if gt >= 85 else "ok", f"GPU sıcaklığı {gt:.0f} °C."))
    ram = data.get("ram_percent")
    if ram is not None and ram >= 90:
        f.append(("warn", f"RAM kullanımı yüksek (%{ram:.0f})."))
    for p in data.get("partitions", []):
        if p["total"] and p["free"] / p["total"] < 0.10:
            f.append(("warn", f"{p['mount']} sürücüsünde boş alan %10'un altında "
                              f"({fmt_bytes(p['free'])} boş)."))
    b = data.get("battery")
    if b and b["percent"] <= 20 and not b["plugged"]:
        f.append(("warn", f"Pil düşük (%{b['percent']:.0f})."))
    if not f:
        f.append(("ok", "Okunabilen verilerde sorun saptanmadı."))
    return f


def collect_health(db=None, sensors: Optional[dict] = None) -> dict[str, Any]:
    from .sensors import read_sensors  # gecikmeli içe aktarma (döngüyü önler)
    smart, notes = collect_smart()
    sens = sensors if sensors is not None else read_sensors()
    parts = []
    for p in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(p.mountpoint)
            parts.append({"mount": p.mountpoint, "total": u.total, "free": u.free, "percent": u.percent})
        except OSError:
            continue
    data: dict[str, Any] = {
        "time": time.time(), "smart": smart, "smart_notes": notes, "sensors": sens,
        "partitions": parts, "ram_percent": psutil.virtual_memory().percent,
        "battery": collect_battery(), "usage_24h": db.usage_summary(86400) if db else None,
        "uptime": time.time() - psutil.boot_time(), "admin": is_admin()}
    data["findings"] = evaluate(data)
    return data


def render_report(d: dict[str, Any]) -> str:
    """İnsan tarafından okunabilir metin rapor."""
    L: list[str] = []
    add = L.append
    add("PULSE SİSTEM SAĞLIK RAPORU")
    add(time.strftime("Oluşturma: %Y-%m-%d %H:%M:%S", time.localtime(d["time"])))
    add(f"Çalışma süresi: {fmt_duration(d['uptime'])}   Yönetici: {'evet' if d['admin'] else 'hayır'}")
    add("")
    add("== BULGULAR ==")
    tag = {"ok": "[TAMAM]", "warn": "[UYARI]", "crit": "[KRİTİK]"}
    for lvl, txt in d["findings"]:
        add(f"{tag[lvl]} {txt}")
    add("")
    add("== SENSÖRLER ==")
    s = d["sensors"]
    if s.get("sensors"):
        add(f"Kaynak: {s.get('source')}")
        for x in s["sensors"]:
            if x.get("value") is not None and x.get("type") == "Temperature":
                add(f"  {x['name']}: {x['value']:.0f} °C")
    for n in s.get("notes", []):
        add(f"  Not: {n}")
    add("")
    add("== DİSK SMART / SAĞLIK ==")
    for k in d["smart"]:
        add(f"- {k.get('name')}  [{k.get('media') or '?'} / {k.get('bus') or '?'}]  kaynak: {k.get('source')}")
        add(f"    Sağlık: {k.get('health') or 'erişilemedi'}   Boyut: {fmt_bytes(k.get('size')) if k.get('size') else '—'}")
        def v(x, suf=""):
            return "erişilemedi" if x is None else f"{x}{suf}"
        add(f"    Sıcaklık: {v(k.get('temp'), ' °C')}   Aşınma: {v(k.get('wear'), '%')}   "
            f"Çalışma saati: {v(k.get('power_on_hours'))}")
        add(f"    Okuma hatası: {v(k.get('read_errors'))}   Yazma hatası: {v(k.get('write_errors'))}")
    for n in d["smart_notes"]:
        add(f"  Not: {n}")
    add("")
    add("== BÖLÜMLER ==")
    for p in d["partitions"]:
        add(f"  {p['mount']}: {fmt_bytes(p['total'] - p['free'])} / {fmt_bytes(p['total'])} (%{p['percent']:.0f})")
    if d.get("battery"):
        b = d["battery"]
        add("")
        add(f"== PİL == %{b['percent']:.0f}, {'şarjda' if b['plugged'] else 'pilde'}")
    u = d.get("usage_24h")
    add("")
    add("== SON 24 SAAT KULLANIM (PULSE kayıtlarından) ==")
    if u and u.get("count"):
        add(f"  Örnek sayısı: {u['count']}")
        add(f"  CPU  ort/maks: %{u['cpu_avg']:.0f} / %{u['cpu_max']:.0f}")
        add(f"  RAM  ort/maks: %{u['ram_avg']:.0f} / %{u['ram_max']:.0f}")
        if u.get("gpu_avg") is not None:
            add(f"  GPU  ort/maks: %{u['gpu_avg']:.0f} / %{u['gpu_max']:.0f}")
    else:
        add("  Henüz kayıt yok (PULSE yeni başlatıldı).")
    return "\n".join(L)
