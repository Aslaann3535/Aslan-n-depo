# FILESCOPE

Windows için profesyonel dosya yönetimi ve disk analiz yazılımı. Python 3.12+ · PySide6 · SQLite · psutil · Matplotlib.

Bir web sitesi değil, gerçek bir masaüstü uygulamasıdır. Tüm disk/dosya bilgisi gerçek dosya sisteminden okunur; arayüzde örnek/sahte veri yoktur (henüz tarama yapılmadıysa ilgili alanlar boş gösterilir).

| Genel Bakış | Disk Analizi |
|---|---|
| ![Genel Bakış](docs/dashboard.png) | ![Disk Analizi](docs/analysis.png) |

> Görüntüler geliştirme ortamında (Linux, Qt offscreen) üretilmiştir; yollar bu yüzden Linux biçimindedir.

## Özellikler

| Modül | Yapılanlar |
|---|---|
| **Genel Bakış** | Gerçek disk listesi, toplam/kullanılan/boş alan, animasyonlu doluluk halkası, son taramanın tür dağılımı, **en büyük 10 dosya**, son tarama bilgisi, **Hızlı Tara** (varsayılan klasörü tarar). Disk kullanımı 15 sn'de bir canlı yenilenir. |
| **Disk Analizi** | Disk/klasör seçimi, arka planda tarama, canlı ilerleme (dosya/klasör/bayt/süre/şu anki yol), **Durdur**, tembel yüklenen klasör ağacı (boyut + pay çubuğu), "radar" halka grafiği (tıklayınca ağaçta bulur), türe göre dağılım, en büyük dosyalar. |
| **Yinelenen Dosyalar** | Boyuta göre ön filtre → ilk 64 KB kısmi karma → **SHA-256** tam doğrulama. Gruplama, yol listesi, konumu aç / dosyayı aç / özellikler, "en eskiyi koru" önerisi (yalnızca işaretler). |
| **Büyük Dosyalar** | 100 MB / 500 MB / 1 GB / özel boyut (KB-MB-GB) filtresi, tür filtresi, ad/yol araması; ada, boyuta, konuma, tarihe göre sıralama. |
| **Dosya Gezgini** | Klasör ağacı, dosya listesi (klasörler üstte), özellikler paneli, "klasör boyutunu hesapla", **Windows Gezgini'nde göster**, türe göre filtre, geri/yukarı/adres çubuğu. |
| **Geçmiş** | Her tarama SQLite'a kaydedilir; önceki taramalar, **iki tarama karşılaştırma** (klasör/tür/yeni-kaybolan dosya farkları), depolama değişimi grafiği (disk anlık görüntüleri + taranan boyut), **JSON ve CSV dışa aktarma**. |
| **Ayarlar** | Tema (Grafit / Siyah / Açık, anında uygulanır), dil altyapısı (TR/EN), varsayılan tarama klasörü, hariç tutulan klasörler, tarama ayarları, veritabanı yedeği, sürüm bilgisi. |

## Kurulum (Windows)

Gereksinim: **Python 3.12 veya üzeri** ([python.org](https://www.python.org/downloads/)).

```bat
cd FILESCOPE
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Ya da çift tıklayın: `run_dev.bat`.

### Testler

```bat
python -m pytest tests -q
```

50 test: tarayıcı (boyutlar, iptal, symlink döngüsü, izin hatası, hard link, RAM sınırı), yinelenen bulucu, veritabanı (kalıcılık, karşılaştırma, yedek, dışa aktarma), güvenlik kuralları ve gerçek arayüz akışları (tarama, iptal, arayüzün donmaması, silme güvenliği, yeniden açılışta kayıtların korunması).

### EXE oluşturma

```bat
build_exe.bat
```

Betik sırasıyla sanal ortam kurar, bağımlılıkları yükler, testleri çalıştırır (başarısızsa durur), ikonu üretir ve PyInstaller ile `dist\FILESCOPE\FILESCOPE.exe` oluşturur (`filescope.spec`, tek klasör, konsolsuz, ikonlu, sürüm bilgili). İkon `python tools/make_icon.py` ile (Pillow) yeniden üretilebilir.

## Veri konumları

| | Geliştirme (`python main.py`) | EXE |
|---|---|---|
| Veritabanı, ayarlar, yedekler | `FILESCOPE\data\` | `%LOCALAPPDATA%\FILESCOPE\data\` |
| Günlük | `FILESCOPE\logs\filescope.log` | `%LOCALAPPDATA%\FILESCOPE\logs\` |

`FILESCOPE_HOME` ortam değişkeni ikisini de geçersiz kılar. Uygulama kapatılıp açıldığında taramalar, disk geçmişi ve ayarlar korunur.

## Güvenlik ve kararlılık

- **Tarama yalnızca okur.** Sistem klasörlerine (`Windows`, `Program Files`, `ProgramData`, disk kökü, kullanıcı klasörünün kendisi…) değiştirici işlem yapılamaz (`core/safety.py`).
- **Silme varsayılan olarak KAPALI.** Ayarlar'dan açılsa bile: dosyalar yalnızca **Geri Dönüşüm Kutusu'na** taşınır (`send2trash`), her işlemde ayrı onay istenir (varsayılan düğme "Vazgeç"), bir gruptaki tüm kopyalar silinemez, korunan yollar reddedilir. Program hiçbir dosyayı kendiliğinden silmez.
- Sembolik bağlantılar ve junction'lar **izlenmez** (döngü imkânsız); sert bağlantılar iki kez sayılmaz.
- Erişilemeyen dosya/klasörler atlanır, sayılır ve `logs/filescope.log`'a yazılır; tarama durmaz. Yakalanmayan hatalar da (iş parçacıkları dahil) günlüğe düşer.
- **RAM kontrollü:** dosya başına nesne tutulmaz; yalnızca en büyük *N* dosya (varsayılan 5000, min-heap) ve ≥1 MB / üst düzey klasör toplamları saklanır. Yinelenen aramada yalnızca ≥ alt sınır (varsayılan 100 KB) dosyalar izlenir; karma 1 MB parçalarla okunur.
- Tarama/arama `QThread` içinde çalışır; iptal güvenlidir (açık dizin tanıtıcıları kapatılır, kısmi sonuç döner). Uygulama kapanırken çalışan görev iptal edilip beklenir.

## Mimari

```
FILESCOPE/
├── main.py                 giriş noktası
├── config/                 sürüm, yollar, kalıcı ayarlar (JSON)
├── core/                   arayüzden bağımsız, test edilebilir katman
│   ├── file_scanner.py     yinelemesiz tarayıcı, en büyük N dosya, klasör toplamları
│   ├── disk_analyzer.py    klasör ağacı, halka grafiği verisi, dosya süzme/sıralama
│   ├── duplicate_finder.py boyut → kısmi karma → SHA-256
│   ├── database.py         SQLite: taramalar, anlık görüntüler, karşılaştırma, yedek
│   ├── reports.py          JSON / CSV dışa aktarma
│   ├── system_info.py      psutil ile disk/sistem bilgisi
│   ├── fileops.py          Gezgin'de göster, özellikler, güvenli (geri dönüşüm kutusu) silme
│   ├── safety.py           korunan yollar, hariç tutma
│   └── logging_setup.py    dönen dosya günlüğü + excepthook
├── ui/
│   ├── main_window.py      gezinti rayı + animasyonlu sayfa yığını
│   ├── dashboard.py  analysis.py  duplicates.py  large_files.py
│   ├── explorer.py   history.py   settings.py
│   ├── context.py workers.py   ortak durum, QThread görev yöneticisi
│   ├── theme.py i18n.py        tema paletleri/QSS, çeviri altyapısı
│   └── widgets/            halka/sunburst/trend grafikleri, ikonlar, tablolar, gezinti rayı…
├── assets/icons|fonts/     uygulama ikonu (.ico/.png)
├── data/  logs/            çalışma verisi (git'e girmez)
├── tests/                  pytest
├── tools/                  make_icon.py, shot.py (ekran görüntüsü)
├── filescope.spec  build_exe.bat  run_dev.bat
```

## Bilinen sınırlar (dürüst notlar)

- Geliştirme ve testler **Linux ortamında** yapıldı (Qt offscreen). Windows'a özgü kod yolları — `explorer /select`, Geri Dönüşüm Kutusu (`send2trash`), junction/gizli öznitelik algılama, `os.startfile`, PyInstaller derlemesi — Windows'ta ilk çalıştırmada doğrulanmalıdır. Bu yollar koşullu yazılmış ve mümkün olanlar test edilmiştir.
- Boyutlar **mantıksal dosya boyutudur** (diskte ayrılan küme boyutu değil); Windows'ta sert bağlantı tekilleştirme yapılmaz (`DirEntry` inode vermez).
- İptal edilen taramalar kısmi sonuç olarak gösterilir ama **geçmişe kaydedilmez**.
- Geçmişte her tarama için en büyük 5000 klasör saklanır; bu yüzden eski bir taramayı yeniden açınca çok küçük klasörler ağaçta görünmeyebilir.
- Dil altyapısı vardır (TR/EN); İngilizce çeviri kapsamı kısmidir ve değişiklik yeniden başlatmada uygulanır.
- Büyük Dosyalar listesi en son taramadaki en büyük *N* dosyayla sınırlıdır (Ayarlar'dan artırılabilir).
