# Ward 13 – Tasarım Planı

**Oyunun adı: Ward 13** (alternatif: The Last Hospital)
Roblox için 2-4 kişilik co-op korku oyunu. Lobide oda kurulur, harita ve zorluk seçilir; her harita rastgele oluşan dev bir açık alandır.

## 1. Hikâye
- **Başlangıç:** Oyuncular hastanenin gizli 13. koğuşunda deneylerin kurbanı olan hastalardır. Uyanıp kaçmaya çalışırlar.
- **Son:** Deneyleri yapan baş doktorun sırrı haritalar boyunca açığa çıkar.
- **Anlatım:** Haritalardaki notlar/hasta dosyaları, eski ses kayıtları (teyp) ve duvar yazıları. Ara sahne yok.

## 2. Lobi ve oda sistemi
- **Lobi:** Hastane giriş salonu. Oyuncular dolaşabilir, ekranda **OYNA** menüsü vardır.
- **OYNA menüsü:** Harita seçilir, haritanın içinden zorluk seçilir (Normal / Zor / Kabus), **ODA KUR**'a basılır.
- **Oda:** Kurucu, aynı lobideki oyunculardan seçip davet eder. Davet edilen kabul ederse odaya girer (en fazla 4 kişi).
- **Başlatma:** Herkes **Hazır**'a basınca kurucu **BAŞLAT**'a basar.
- **Asansör animasyonu:** Lobide yürünen asansör yoktur. Oyun başlarken ekranda asansör kapıları kapanır, metal çarpma sesi gelir, ekran sallanır, sonra oyuncular haritada uyanır.

## 3. Haritalar
Haritalar **sırayla** açılır: bir haritayı bitiren, sonrakini açar. Odadaki herkesin seçilen haritayı açmış olması gerekir.

| Sıra | Harita | Kısaca |
|---|---|---|
| 1 | Terk edilmiş hastane | Hasta koğuşu, morg, laboratuvar, bodrum, başhekimlik |
| 2 | Akıl hastanesi | Hücreler, tedavi odaları, avlu; daha karanlık, labirent gibi |
| 3 | Yeraltı deney tesisi | 13. koğuşun asıl sırrı; laboratuvarlar, kafesler, soğutma odaları |
| 4 | Hastanenin çatısı/kulesi | Son harita: fırtınada çatı ve kule, kaçış |

- **Zorluk:** Bütün haritalar zor. Her haritada ayrıca Normal / Zor / Kabus seçilir. Kabus'ta tek vuruşta ölüm, daha az eşya, daha hızlı yaratıklar.
- **Yapı:** Her harita tek dev bir açık alandır. 5 **kanat**tan (bölümden) oluşur; her kanadın kilidi bir önceki kanatta bulunan anahtar/kartla açılır.
- **Bosslar:** Her kanatta bir boss vardır.
- **Rastgele:** Koridorlar, odalar, anahtar ve eşya yerleri her oyunda farklıdır.
- **Büyüklük:** Büyük (yaklaşık 30-45 dakika). Kapıları ve anahtarları bulmak zor olmalı; çok sayıda sahte kapı ve oda.
- **Yapım:** Harita kodla oluşturulur (oyuncunun bilgisayarına Blender gerekmez). Detaylı 3D modeller (yatak, yaratık vb.) ayrıca hazırlanıp Studio'ya eklenir.

### Açık harita nasıl çalışır (ilk harita: Terk edilmiş hastane)
- **Sıra:** Asansör odası -> A Koğuş -> B Morg -> C Laboratuvar -> D Bodrum -> E Başhekimlik -> Çıkış odası. Kanatların sırası sabit, içleri her oyunda rastgele.
- **Kanat:** Yaklaşık 240 x 185 birim. 5 x 4 kavşaklı geniş koridor ağı (16 birim). Bazı koridorlar kapalı, çıkmaz sokaklar var. Her kanatta yaklaşık 30 oda, 40 gerçek ve 70 sahte (kilitli) kapı.
- **Yön bulma:** Koridor duvarlarında 2 **kat planı** var. İncelenince kanadın haritası, "Buradasınız", giriş ve çıkış kapısı görünür. Anahtarın yeri görünmez.
- **Anahtar (karışık):**
  - **Arama:** Anahtar odalardan birindeki bir dolapta saklı (girişten uzak odalardan biri).
  - **Bulmaca:** 3 sigorta odalara dağılmış. Sigorta kutusuna takılınca elektrik gelir, yanındaki dolap açılır, anahtar içinde.
  - **Boss:** Anahtar boss'un boynunda asılı. Boss odasının duvarlarında 3 şalter var; üçü de indirilince boss sersemler ve anahtar yere düşer. Boss'a vurulmaz: biri boss'u oyalarken diğerleri şalterleri indirir. Son kanat her zaman boss.
- **Takım malı:** Anahtar ve sigortalar takımın ortak malı. Biri bulunca herkes görür.
- **Dolaplar:** Dolap, çekmece ve sandıklar aranabilir (basılı tut). İçinden pil (+35) çıkabilir, çoğu boş.
- **Ölüm:** Canı biten oyuncu birkaç saniye sonra öldüğü kanadın girişinde doğar. Envanter gelince ceza olarak bir eşyasını kaybedecek.
- **Bitiş:** Son kanadın kapısından sonra çıkış odasındaki ÇIKIŞ kapısından kaçılır.
- **Performans:** Başta sadece asansör odası ve ilk 2 kanat kurulur. Bir kanat kapısı açılınca iki ilerideki kanat kurulur.

## 4. Yaratıklar
- **Tarz:** Ürkütücü ama kansız (tüm yaşlara uygun)
- **Tema:** Deney geçirmiş, bozulmuş hastalar

### Gezgin (ilk yaratık, yapıldı)
- Uzun, sıska, gözleri sargılı bir hasta. **Görmez, sesle avlanır.**
- **Ses:** Koşmak çok gürültülü (42 birim), yürümek az (11), durmak sessiz. Kapı açmak, kilitli kapıyı zorlamak, dolap aramak, sigorta takmak, şalter indirmek ve büyük kapıyı açmak da ses çıkarır. Ses koridorlardan dolaşarak gider (duvarın arkasındaki koşu daha az duyulur).
- **Davranış:** Gezinir; ara sıra oyuncuların çevresine doğru gelir. Ses duyunca oraya gider, yüksek ya da yakın sesse koşar (oyuncunun yürüyüşünden hızlı, koşusundan yavaş). Duymayı bırakınca son duyduğu yerin çevresini arar. Kapıları iterek açar.
- **Yakalanınca:** 1 can gider (ekran kızarır, kamera yaratığa döner). Yaratık birkaç saniye uzaklaşır, kimseyi duymaz. 4 saniye dokunulmazlık.
- **Kaçmak:** Koşarak aradaki mesafeyi aç, sonra yürü ya da dur; ya da bir dolaba saklan. Peşindeyken gözünün önünde dolaba girersen seni oradan çeker.
- **Sayı:** Normal 1-1-1-1-2, Zor 1-1-2-2-2, Kabus 1-2-2-2-3 (kanat başına). İlk kanatta oyun başladıktan biraz sonra gelir (Normal 45 sn).
- Yaklaştıkça ekranın kenarları kızarır, kamera titrer, ağır adım sesleri duyulur.

### Saklanma (yapıldı)
- Odalardaki ve koridorlardaki dolaplara (locker) girilir. İçeriden havalandırma aralıklarından bakılır, fener kapanır. E ile çıkılır. Bir dolapta bir kişi.

### Boss odası (yapıldı)
- Boss odadan çıkmaz, odaya gireni kovalar (sütunların etrafından dolaşır). 3 şalter indirilince sersemler. Kırmızı gözlü, maskeli dev doktor; önlüğünün rengi kanadın temasına göre değişir.

### Bosslar
Her boss farklı oynanır: kimi kovalar, kimi saklambaç oynatır. Vücut tipleri:
- Çok uzun ve ince: tavana değer, uzun kolları var, yavaş ama uzaktan yakalar
- Obez ve dev: yavaş ama duvarları kırarak gelir
- Sürünen/örümcek: dört ayak üstünde çok hızlı, duvarlarda gezer
- Çok kafalı: birbirine yapışmış birkaç hasta, farklı yönlere bakar
- Baş doktor: kendine de deney yapmış son boss

> Hangi boss'un hangi haritada ve kanatta olacağı henüz kesin değil.

### Küçük tehlikeler (haritada rastgele çıkar)
- **Cam kırıkları (yapıldı):** Bazı koridorlarda yerde cam var. Üstünden geçmek (yürürken bile) çok ses çıkarır. Ekrandaki SES göstergesi kırmızıya fırlar.
- **Işık söndüren:** Işıklar titreyip söner, karanlıkta bir şey yaklaşır, saklanman gerekir
- **Tavan sürüngüsü:** Tavanda gezer, altından geçerken yukarı bakmazsan saldırır
- **Bakarsan saldırır:** Ona bakarsan canın azalır, başını çevirmen gerekir
- **Sahte kapı:** Kapı gibi görünen bir yaratık; yanlış kapıyı açarsan hasar alırsın

## 5. Oyuncu ve mekanikler
- **Co-op:** 2-4 kişi
- **Can:** 3 vuruş (Kabus'ta 1)
- **Ölüm:** Canı biten oyuncu birkaç saniye sonra öldüğü kanadın girişinde doğar, ceza olarak bir eşyasını kaybeder (envanter gelince).
- **Mekanikler:** Fener + pil (el feneri sağ elde, birinci şahısta ekranda görünür; pil azalınca titrer), saklanma (dolap, yatak altı), anahtar/eşya toplama, koşma + stamina
- **Bulmacalar:** Sigorta/elektrik, iki kişilik (biri kolu tutar, öteki geçer), doğru hasta dosyasını bulma
- **Envanter:** 6 slot
- **Eşyalar:**
  - İlaç/sargı: 1 can doldurur
  - Adrenalin iğnesi: kısa süre sınırsız stamina
  - Kilit maymuncuğu: anahtarsız kapı açar
  - İşaret fişeği: yaratığı kısa süre kör eder

## 6. İlerleme ve ekonomi
- **Para:** Haritada (çekmece, dolap) bulunur. Oyun sonunda ne kadar ilerlendiğine göre de verilir.
- **Harcama:** Lobide oyun öncesi eşya, kozmetik (fener rengi, kıyafet), haritada çıkan gizemli satıcı
- **Kayıt:** Oyun ortasında kayıt yok. Açılan haritalar ve para kaydedilir.

## 7. Görsellik, ses ve arayüz
- **Grafik:** Gerçekçi karanlık (sis, gölgeler). Telefonda akıcı çalışması için bir grafik kalitesi ayarı eklenecek.
- **Kamera:** 1. ve 3. şahıs, oyuncu seçer
- **Cihazlar:** Bilgisayar, telefon/tablet, konsol/gamepad
- **Ses:** Yapay zekâyla üretilen kendi seslerimiz. Roblox'un varsayılan adım sesi kapalı. Her yaratığın kendine has sesi, ortam sesleri, boss müziği, proximity sesli sohbet.
- **Dil:** Türkçe + İngilizce (oyuncunun diline göre otomatik)
- **HUD:** Can + stamina, pil göstergesi, takım arkadaşları (isim ve can)
- **E göstergesi:** Kendi tasarımımız, sade ve karanlık, yuvarlak. Basılı tutulan işlerde etrafındaki halka dolar. (Örnekler: `docs/e-gostergesi-ornekler.png`, seçilen: 1 · Yuvarlak)

## 8. Sosyal özellikler
- Başarımlar/rozetler
- Liderlik tablosu
- Ölüm ekranında ipucu (seni öldüren yaratıktan nasıl kaçılacağı)
- Yaratık ansiklopedisi (karşılaşılan yaratıklar açılır)

## 9. Para kazanma (sonraki aşama)
- Önce oyunu bitireceğiz, para sistemleri sonra eklenecek
- Robux ile satılacaklar: kozmetik paketler, yeniden doğma (tek seferlik), VIP gamepass, oyun içi para paketi

## 10. Teknik
- Kodların hepsini Claude yazar (Luau)
- Kodlar Studio'ya **Rojo** ile aktarılır
- Harita kodla oluşturulur; detaylı modeller ayrıca hazırlanır
- Şimdilik lobi ve oyunlar aynı sunucuda çalışır (Studio'da test edilebilsin diye). Her oyun kendi haritasını lobiden uzakta kurar. Oyun yayınlanınca lobi ve oyun ayrı yerlere (place) taşınabilir.

## Yol haritası
1. ~~Lobi, OYNA menüsü, oda sistemi, asansör animasyonu, yuvarlak E göstergesi~~ (bitti)
2. ~~Açık harita üretici: kanatlar, koridorlar, odalar, sahte kapılar, anahtarlar, kat planları (ilk harita: Terk edilmiş hastane)~~ (bitti)
3. ~~Yaratıklar: sesle avlanan gezgin, saklanma, boss odası ve şalterler, cam kırıkları~~ (bitti; diğer yaratık ve tehlikeler sonra eklenecek)
4. **Görseller:** Blender'da modüler parçalar (duvar, kapı, zemin, eşyalar, yaratıklar) (sıradaki iş)
   - Gezgin modeli hazır (iskelet gibi sıska, yere kadar kollar, sarkık çene, sargılı gözler): `blender/hunter.py` → `assets/Hunter.fbx` (önizleme: `docs/hunter-*.png`). Studio'da ServerStorage/Assets/Hunter olarak durursa oyun onu kullanır, yoksa blok model.
5. Eşyalar, envanter, bulmacalar
6. Sesler (yapay zekâyla üretilecek)
7. Diğer 3 harita
8. Para, dükkân, başarımlar

## Açık konular
- Bossların hangi harita ve kanatta olacağı, isimleri ve detaylı davranışları
- Kanatlara özgü bulmaca detayları
