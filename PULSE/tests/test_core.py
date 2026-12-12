import os
import subprocess
import sys
import time

import psutil
import pytest

from core import health, startup_manager as sm
from core.cpu_monitor import CpuMonitor
from core.database import Database
from core.disk_monitor import DiskMonitor
from core.gpu_monitor import parse_gpu_counters, parse_nvidia_smi, vendor_of
from core.network_monitor import NetworkMonitor
from core.process_manager import ProcessManager, protected_reason
from core.ram_monitor import RamMonitor
from core.sensors import pick_cpu_temp, pick_gpu_temp
from core.system_info import collect_system_info
from core.util import RateCounter, fmt_bytes, fmt_duration, fmt_rate


# ----------------------------------------------------------------- util
def test_fmt_bytes():
    assert fmt_bytes(0) == "0 B"
    assert fmt_bytes(1536) == "1.5 KB"
    assert fmt_bytes(None) == "—"
    assert fmt_rate(1024 ** 2) == "1.0 MB/s"
    assert fmt_duration(3725) == "1sa 2dk 5sn"


def test_rate_counter():
    r = RateCounter()
    assert r.update(1000, now=0.0) == 0.0
    assert r.update(3000, now=2.0) == 1000.0
    assert r.update(10, now=3.0) == 0.0  # sayaç sıfırlandı -> negatif yok


# ------------------------------------------------------------ ölçümler (gerçek sistem)
def test_cpu_sample():
    m = CpuMonitor()
    time.sleep(0.2)
    s = m.sample()
    assert 0 <= s["percent"] <= 100
    assert len(s["per_core"]) == m.logical
    assert m.model


def test_ram_sample():
    s = RamMonitor().sample()
    assert s["total"] > 0 and 0 <= s["percent"] <= 100
    assert s["used"] + s["available"] == s["total"]


def test_disk_and_network_sample():
    d = DiskMonitor(); d.sample(); time.sleep(0.2)
    ds = d.sample()
    assert ds["read_bps"] >= 0 and ds["write_bps"] >= 0 and ds["partitions"]
    n = NetworkMonitor(); n.sample(); time.sleep(0.2)
    ns = n.sample()
    assert ns["down_bps"] >= 0 and ns["recv_session"] >= 0


def test_system_info_has_sections():
    info = collect_system_info()
    assert "İşletim Sistemi" in info["sections"] and "İşlemci" in info["sections"]


# --------------------------------------------------------------- GPU ayrıştırıcılar
def test_parse_nvidia_smi():
    out = "NVIDIA GeForce RTX 3060, 37, 1024, 12288, 51, 1500, 7000, 42.50, [N/A], 551.23\n"
    g = parse_nvidia_smi(out)[0]
    assert g["name"].startswith("NVIDIA") and g["util"] == 37.0
    assert g["vram_used"] == 1024 * 1024 * 1024 and g["vram_total"] == 12288 * 1024 * 1024
    assert g["fan_percent"] is None  # [N/A] sahte değere çevrilmez
    assert g["power_w"] == 42.5


def test_parse_gpu_counters():
    data = {"engine": [
        {"InstanceName": "pid_1_luid_0x00000000_0x0000AAAA_phys_0_eng_0_engtype_3D", "CookedValue": 30.0},
        {"InstanceName": "pid_2_luid_0x00000000_0x0000AAAA_phys_0_eng_0_engtype_3D", "CookedValue": 25.0},
        {"InstanceName": "pid_2_luid_0x00000000_0x0000AAAA_phys_0_eng_1_engtype_Copy", "CookedValue": 5.0}],
        "memory": [{"InstanceName": "luid_0x00000000_0x0000AAAA_phys_0", "CookedValue": 2048}]}
    util, mem = parse_gpu_counters(data)
    assert util["0x00000000_0x0000AAAA"] == 55.0  # engtype'ların en büyüğü
    assert mem["0x00000000_0x0000AAAA"] == 2048


def test_vendor():
    assert vendor_of("AMD Radeon RX 6800") == "AMD"
    assert vendor_of("Intel(R) UHD Graphics") == "Intel"
    assert vendor_of("NVIDIA GeForce GTX 1650") == "NVIDIA"


# --------------------------------------------------------------- sensörler
def test_pick_temps():
    s = [{"name": "CPU Package", "identifier": "/intelcpu/0/temperature/0", "type": "Temperature", "value": 61.0},
         {"name": "Core #1", "identifier": "/intelcpu/0/temperature/1", "type": "Temperature", "value": 58.0},
         {"name": "GPU Core", "identifier": "/gpu-nvidia/0/temperature/0", "type": "Temperature", "value": 47.0}]
    assert pick_cpu_temp(s) == 61.0
    assert pick_gpu_temp(s) == 47.0
    assert pick_cpu_temp([]) is None  # sensör yoksa uydurma yok


# --------------------------------------------------------------- güvenlik
def test_protected_processes():
    assert protected_reason(4, "System", None)
    assert protected_reason(os.getpid(), "python", None) == "PULSE'un kendisi"
    assert protected_reason(999999, "csrss.exe", None)
    assert protected_reason(999999, "svchost.exe", "NT AUTHORITY\\SYSTEM")
    assert protected_reason(999999, "notepad.exe", "PC\\user") is None


def test_cannot_terminate_self_or_protected():
    ok, msg = ProcessManager.terminate(os.getpid())
    assert not ok and "Engellendi" in msg
    assert psutil.Process().is_running()


def test_terminate_child_process():
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        ok, _ = ProcessManager.check_terminate(p.pid)
        assert ok
        ok, msg = ProcessManager.terminate(p.pid)
        assert ok, msg
        assert p.wait(5) is not None
    finally:
        if p.poll() is None:
            p.kill()


def test_process_snapshot():
    pm = ProcessManager(); time.sleep(0.2)
    rows, meta = pm.snapshot()
    assert rows and meta["process_count"] == len(rows)
    assert any(r["pid"] == os.getpid() for r in rows)


# --------------------------------------------------------------- başlangıç
def test_startup_approved_flags():
    assert sm.is_enabled_from_approved(None) is True
    assert sm.is_enabled_from_approved(sm.make_approved_value(True)) is True
    assert sm.is_enabled_from_approved(sm.make_approved_value(False)) is False
    assert len(sm.make_approved_value(False)) == 12 and len(sm.make_approved_value(True)) == 12
    assert sm.is_enabled_from_approved(b"\x06" + b"\x00" * 11) is True
    assert sm.is_enabled_from_approved(b"\x07" + b"\x00" * 11) is False


@pytest.mark.skipif(sys.platform == "win32", reason="Windows dışı davranış")
def test_startup_unsupported_on_non_windows():
    m = sm.StartupManager()
    assert m.list_entries() == []
    ok, msg = m.set_enabled(sm.StartupEntry("x", "y", "HKCU Run", "run", "HKCU", True, False), False)
    assert not ok and "Windows" in msg


# --------------------------------------------------------------- veritabanı
def test_database(tmp_path):
    db = Database(str(tmp_path / "t.db"))
    assert db.get_setting("refresh", 1.0) == 1.0
    db.set_setting("refresh", 2.0); db.set_setting("refresh", 5.0)
    assert db.get_setting("refresh") == 5.0
    now = time.time()
    db.add_usage(10, 20, None, 1, 2, 3, 4, ts=now - 10)
    db.add_usage(30, 40, 50, 1, 2, 3, 4, ts=now)
    summ = db.usage_summary(3600)
    assert summ["count"] == 2 and summ["cpu_max"] == 30 and summ["cpu_avg"] == 20
    db.add_perf_record("cpu_high", "CPU", 95.0, "test")
    assert db.recent_perf_records()[0]["kind"] == "cpu_high"
    rid = db.add_report("T", "gövde", {"a": 1})
    assert db.list_reports()[0]["id"] == rid and db.get_report(rid)["body"] == "gövde"
    db.close()


# --------------------------------------------------------------- sağlık
def test_smartctl_parse_and_findings():
    nvme = {"model_name": "Test NVMe", "device": {"name": "/dev/nvme0", "protocol": "NVMe"},
            "smart_status": {"passed": True}, "temperature": {"current": 64},
            "power_on_time": {"hours": 1200},
            "nvme_smart_health_information_log": {"percentage_used": 85, "media_errors": 2}}
    d = health.parse_smartctl(nvme)
    assert d["wear"] == 85 and d["temp"] == 64 and d["health"] == "Healthy"
    f = health.evaluate({"smart": [d], "sensors": {"cpu_temp": 96.0}, "partitions": [], "ram_percent": 50})
    levels = {lvl for lvl, _ in f}
    assert "crit" in levels and "warn" in levels
    assert any("aşınma" in t for _, t in f)


def test_report_renders_without_data():
    data = health.collect_health()
    text = health.render_report(data)
    assert "SAĞLIK RAPORU" in text and "BULGULAR" in text
