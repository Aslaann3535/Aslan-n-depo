# Ward 13 – Tasarım Planı

**Oyunun adı: Ward 13** (alternatif: The Last Hospital)
Roblox için co-op korku oyunu. Odadan odaya ilerlenir, her 10. odada bir boss vardır.

## 1. Hikâye
- **Başlangıç:** Oyuncular hastanenin gizli 13. koğuşunda deneylerin kurbanı olan hastalardır. Uyanıp kaçmaya çalışırlar.
- **Lobi:** Sedyeler ve asansör. Oyuncular asansörle 13. kata inerek oyuna başlar.
- **Son (50. oda):** Deneyleri yapan baş doktor bulunur ve sır ortaya çıkar. Bu son, 100 odalık devama kapı açar.
- **Anlatım:** Odalardaki notlar/hasta dosyaları, eski ses kayıtları (teyp) ve duvar yazıları. Ara sahne yok.

## 2. Odalar ve harita
| Konu | Karar |
|---|---|
| Uzunluk | Önce 50 oda, sonra güncellemeyle 100 oda |
| Dizilim | Rastgele (her oyunda farklı oda sırası) |
| Kapılar | Numaralı kapılar (001, 002, ...) |
| Oda türleri | Koridor + hasta odaları, ameliyathane/morg, laboratuvar, bodrum/kazan dairesi |
| Bulmaca miktarı | Orta (bazı odalarda) |
| Bulmaca türleri | Sigorta/elektrik, iki kişilik (biri kolu tutar, öteki geçer), doğru hasta dosyasını bulma |

## 3. Yaratıklar
- **Tarz:** Ürkütücü ama kansız (tüm yaşlara uygun)
- **Tema:** Deney geçirmiş, bozulmuş hastalar

### Bosslar (her 10. oda)
Her boss farklı bir sahne ister: kimi kovalar, kimi saklambaç oynatır.
| Oda | Boss | Vücut tipi |
|---|---|---|
| 10 | (isim yok) | Çok uzun ve ince: tavana değer, uzun kolları var, yavaş ama uzaktan yakalar |
| 20 | (isim yok) | Obez ve dev: yavaş ama duvarları kırarak gelir |
| 30 | (isim yok) | Sürünen/örümcek: dört ayak üstünde çok hızlı, duvarlarda gezer |
| 40 | (isim yok) | Çok kafalı: birbirine yapışmış birkaç hasta, farklı yönlere bakar |
| 50 | Baş doktor | Kendine de deney yapmış son boss |

> Sıralama ve isimler henüz kesin değil.

### Küçük tehlikeler (odalarda rastgele çıkar)
- **Işık söndüren:** Işıklar titreyip söner, karanlıkta bir şey yaklaşır, saklanman gerekir
- **Tavan sürüngüsü:** Tavanda gezer, altından geçerken yukarı bakmazsan saldırır
- **Bakarsan saldırır:** Ona bakarsan canın azalır, başını çevirmen gerekir
- **Sahte kapı:** Kapı gibi görünen bir yaratık; yanlış kapıyı açarsan hasar alırsın

## 4. Oyuncu ve mekanikler
- **Co-op:** 2-4 kişi
- **Can:** 3 vuruş
- **Co-op'ta ölüm:** Canı biten oyuncu yere düşer, arkadaşı birkaç saniye içinde gelip kaldırırsa devam eder. *(Varsayım: kaldırılmazsa izleyici olur.)*
- **Mekanikler:** Fener + pil, saklanma (dolap, yatak altı), anahtar/eşya toplama, koşma + stamina
- **Envanter:** 6 slot
- **Eşyalar:**
  - İlaç/sargı: 1 can doldurur
  - Adrenalin iğnesi: kısa süre sınırsız stamina
  - Kilit maymuncuğu: anahtarsız kapı açar
  - İşaret fişeği: yaratığı kısa süre kör eder

## 5. İlerleme ve ekonomi
- **Para:** Odalarda (çekmece, dolap) bulunur. Oyun sonunda kaç odaya gelindiğine göre de verilir.
- **Harcama:** Lobide oyun öncesi eşya, kozmetik (fener rengi, kıyafet), bazı odalarda çıkan gizemli satıcı
- **Zorluk:** Normal + Zor (zor modda daha az eşya, daha hızlı yaratıklar)
- **Kayıt:** Yok. Her oyun 1. odadan başlar.

## 6. Görsellik, ses ve arayüz
- **Grafik:** Gerçekçi karanlık (sis, gölgeler). Telefonda akıcı çalışması için bir grafik kalitesi ayarı eklenecek.
- **Kamera:** 1. ve 3. şahıs, oyuncu seçer
- **Cihazlar:** Bilgisayar, telefon/tablet, konsol/gamepad
- **Ses:** Her yaratığın kendine has sesi, ortam sesleri, boss müziği, proximity sesli sohbet
- **Dil:** Türkçe + İngilizce (oyuncunun diline göre otomatik)
- **HUD:** Can + stamina, pil göstergesi, takım arkadaşları (isim ve can)

## 7. Sosyal özellikler
- Başarımlar/rozetler
- Liderlik tablosu
- Ölüm ekranında ipucu (seni öldüren yaratıktan nasıl kaçılacağı)
- Yaratık ansiklopedisi (karşılaşılan yaratıklar açılır)

## 8. Para kazanma (sonraki aşama)
- Önce oyunu bitireceğiz, para sistemleri sonra eklenecek
- Robux ile satılacaklar: kozmetik paketler, yeniden doğma (tek seferlik), VIP gamepass, oyun içi para paketi

## 9. Teknik
- Kodların hepsini Claude yazar (Luau)
- Kodlar Studio'ya **Rojo** ile aktarılır
- Harita ve modeller **Blender**'da yapılır, Roblox'a import edilir
- Odalar hazır şablonlardan kodla rastgele dizilir

## Açık konular
- Bossların isimleri ve detaylı davranışları
- Odalara özgü bulmaca detayları
