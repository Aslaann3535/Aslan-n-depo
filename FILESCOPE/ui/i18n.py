"""Basit çeviri altyapısı.

Kaynak dil Türkçe'dir. `t("metin")` seçili dil Türkçe ise metni aynen, İngilizce ise
`EN` tablosundaki karşılığını döndürür (tabloda yoksa Türkçe metin kalır).
Dil değişikliği uygulama yeniden başlatıldığında etkinleşir.
Yeni dil eklemek için `TABLES`'a bir sözlük eklemek yeterlidir.
"""
from __future__ import annotations

_lang = "tr"

LANGUAGES = {"tr": "Türkçe", "en": "English"}

EN = {
    "Genel Bakış": "Overview", "Disk Analizi": "Disk Analysis", "Yinelenen Dosyalar": "Duplicate Files",
    "Büyük Dosyalar": "Large Files", "Dosya Gezgini": "File Explorer", "Geçmiş": "History",
    "Ayarlar": "Settings", "Hızlı Tara": "Quick Scan", "Taramayı Başlat": "Start Scan", "Durdur": "Stop",
    "Diskler": "Drives", "Toplam": "Total", "Kullanılan": "Used", "Boş": "Free",
    "En Büyük 10 Dosya": "Top 10 Largest Files", "Son Tarama": "Last Scan",
    "Klasör Seç…": "Choose Folder…", "Klasörler": "Folders", "Dosyalar": "Files", "Türler": "Types",
    "Konumu Aç": "Show in Explorer", "Özellikler": "Properties", "Karşılaştır": "Compare",
    "Dışa Aktar": "Export", "Tema": "Theme", "Dil": "Language", "Kaydet": "Save",
    "Henüz tarama yok": "No scans yet", "Hazır": "Ready", "Tara": "Scan", "Ad": "Name", "Boyut": "Size",
    "Konum": "Location", "Değiştirilme": "Modified", "Tümü": "All",
}

TABLES = {"en": EN}


def set_language(code: str) -> None:
    global _lang
    _lang = code if code in LANGUAGES else "tr"


def language() -> str:
    return _lang


def t(text: str) -> str:
    if _lang == "tr":
        return text
    return TABLES.get(_lang, {}).get(text, text)
