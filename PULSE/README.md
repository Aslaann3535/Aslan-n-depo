# PULSE 1.0 — Windows Donanım İzleme

Python 3.12+ ve PySide6 ile yazılmış, koyu temalı, gerçek zamanlı bir Windows sistem izleme uygulaması.
FILESCOPE'tan bağımsızdır. **Tüm değerler gerçek donanımdan okunur; okunamayan/desteklenmeyen alan için
sahte değer gösterilmez, nedeni yazılır.**

## Çalıştırma

```
pip install -r requirements.txt
python main.py
```
Thonny'de `main.py` dosyasını açıp ▶ ile çalıştırabilirsiniz (Thonny'nin kullandığı Python'a
`Araçlar → Paketleri yönet` üzerinden `PySide6 psutil pyqtgraph numpy nvidia-ml-py` kurun).

## EXE oluşturma (Windows)

`build_exe.bat` çift tıklayın veya `python build_exe.py` çalıştırın → `dist\PULSE.exe`
(PyInstaller, tek dosya, konsolsuz, `pulse.spec`). `data\` ve `logs\` EXE'nin yanında oluşturulur;
yazılamıyorsa `%LOCALAPPDATA%\PULSE\` kullanılır.

## Modüller

| Modül | Veri kaynağı |
|---|---|
| Dashboard | CPU, RAM, GPU, disk, ağ özeti + birleşik canlı grafik |
| CPU | psutil; model: kayıt defteri; sıcaklık: bkz. sensörler |
| GPU | NVIDIA: NVML (yedek: nvidia-smi). AMD/Intel: Windows GPU performans sayaçları |
| RAM | psutil (kullanılan = toplam − kullanılabilir) + sayfa dosyası |
| Disk | psutil bölüm kapasitesi, toplam ve fiziksel disk başına G/Ç hızı |
| Ağ | anlık hız, oturum/açılış toplamı, arayüz tablosu |
| İşlemler | psutil; CPU/RAM sıralama, arama, **onaylı** sonlandırma |
| Başlangıç | Run anahtarları + Başlangıç klasörleri; **onaylı** etkinleştirme/devre dışı |
| Sistem Bilgisi | CIM/WMI: OS, CPU, anakart, BIOS, RAM modülleri, GPU |
| Sistem Sağlığı | Windows Storage API / `smartctl` SMART, sensörler, pil; rapor + geçmiş |

## Donanım desteği ve sınırlar (açık)

* **NVIDIA**: kullanım, VRAM, sıcaklık, çekirdek/bellek frekansı, güç, fan (kartın sunduğu kadar).
* **AMD / Intel**: kullanım ve VRAM kullanımı Windows "GPU Engine/Adapter Memory" sayaçlarından
  (Görev Yöneticisi ile aynı kaynak). Toplam VRAM kayıt defterinden. **Sıcaklık/frekans/güç/fan için standart
  bir Windows API'si yoktur**; AMD ADL/ADLX ve Intel IGCL için bu sürümde bağlayıcı kullanılmaz. Bu alanlar
  "Desteklenmiyor" yazar — yalnızca *LibreHardwareMonitor* (yönetici olarak) çalışıyorsa PULSE onun WMI
  sensörlerinden temp/frekans okur. Birden fazla NVIDIA-dışı GPU varsa sayaç–adaptör eşleştirmesi güvenilir
  olmadığından kullanım gösterilmez ve bu belirtilir.
* **CPU sıcaklığı**: Windows doğrudan sunmaz. Kaynaklar: LibreHardwareMonitor/OpenHardwareMonitor WMI,
  ACPI ısı bölgesi (çoğu cihazda yönetici + bazı anakartlarda yok). Hiçbiri yoksa "Desteklenmiyor".
* **SMART**: Windows Storage API'nin verdiği sayaçlar (sıcaklık/aşınma/hata sayıları sürücüye ve izne bağlıdır)
  veya PATH'te `smartctl` varsa smartmontools. Erişilemeyen değer "erişilemedi" yazar.
* **Anakart/BIOS**: WMI sunuyorsa gösterilir; bazı OEM sistemlerde boş gelir.

## Güvenlik

* **Yönetici izni** gerektirenler arayüzde belirtilir: HKLM/ortak Başlangıç girdilerini değiştirme, bazı
  sensörler/SMART sayaçları, başka kullanıcıların işlemleri. Üst çubukta mevcut yetki gösterilir.
  PULSE kendiliğinden yükselmez (`uac_admin=False`); gerekirse sağ tık → *Yönetici olarak çalıştır*.
* İşlem sonlandırma yalnızca onay penceresinden sonra çalışır. **Engellenenler**: PULSE'un kendisi ve üst
  işlemi, PID 0/4, `csrss/wininit/winlogon/services/lsass/svchost/dwm...`, `NT AUTHORITY\SYSTEM` altındaki
  işlemler. `explorer.exe` vb. için ek uyarı gösterilir. Önce nazik sonlandırma, kapanmazsa ayrıca onayla zorla.
* Başlangıç değişikliği onay ister ve kaydı silmez; Görev Yöneticisi'nin kullandığı `StartupApproved`
  bayrağını değiştirir (geri alınabilir).
* Sistem ayarlarına yazan başka bir işlem yoktur. Tüm hatalar ve kullanıcı onaylı değişiklikler
  `logs/pulse.log` dosyasına yazılır (dönen log).

## Gerçek zamanlı mimari

`SamplerThread` (CPU/RAM/disk/ağ, ayarlanabilir 0,5–5 sn), `GpuThread`, `SensorThread` (5 sn),
`ProcessThread` ve tek seferlik işler için `TaskRunner` hepsi `QThread`'dir; arayüz iş parçacığı yalnızca
sinyal alır. Kapanışta tüm iş parçacıklarına durdurma bayrağı verilir ve `wait()` ile beklenir.
Yenileme aralığı üst çubuktan seçilir ve kaydedilir.

## Veritabanı (`data/pulse.db`, SQLite)

`settings` (yenileme aralığı vb.), `usage_history` (5 sn'de bir CPU/RAM/GPU/disk/ağ), `perf_records`
(ör. CPU 5 örnek boyunca ≥%90), `reports` (sağlık raporu geçmişi). 30 günden eski kayıtlar kapanışta silinir.

## Testler

```
python -m pytest -q
```
Gerçek sistem ölçümleri, ayrıştırıcılar (nvidia-smi, GPU sayaçları, smartctl), güvenlik kuralları,
veritabanı ve arayüzün (offscreen) açılıp iş parçacıklarını kapatması test edilir.

## Proje yapısı

```
PULSE/
  main.py  requirements.txt  README.md  pulse.spec  build_exe.bat  build_exe.py
  core/   cpu_/gpu_/ram_/disk_/network_monitor, process_manager, startup_manager,
          system_info, health, sensors, database, workers, logger, paths, util
  ui/     main_window, dashboard, *_page, base_page, widgets/ (tema, grafik, gösterge, menü, ikonlar)
  assets/ icons/ fonts/   data/   logs/   tests/   tools/make_icon.py
```
