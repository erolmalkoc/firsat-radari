# Fırsat Radarı — kısa tasarım (2026-12-04)

**Amaç:** Yerelde çalışan, 2 saatte bir kendini yenileyen "kaçırma" sitesi.
Kısa süreli fırsatlar (Pegasus'un Genç BolBol 4. yıl kampanyası gibi), 0 faiz/banka
kampanyaları, kart iptal "elde tutma" teklifleri gibi az bilinen taktikler, Amazon vb.
indirimler. Bunların yanında faiz/ekonomi, borsa, savaş/dünya ve Twitter gündemi.
Kartlar kısa, tıklayınca somut detay ve kaynak açılıyor.

**Hedef dışı:** Yatırım tavsiyesi, belirli ürün için fiyat alarmı (sonraki adım),
herkese açık yayın.

**Yaklaşım:** Gemini'nin Google arama aracının kotası yok. Bu yüzden ajanlar
"kaynak tara + Gemini editör" düzeninde çalışıyor.

**Akış:**
1. Her ajan kendi kaynaklarını toplar: Bing Haberler RSS (doğrudan link + açıklama),
   Google Haberler RSS, AA/BloombergHT/Dünya/Habertürk/BBC RSS, trends24 (X Türkiye),
   Google Trends TR, Ekşi gündem, DonanımHaber Sıcak Fırsatlar.
2. Gemini'ye SEÇ yönergesi gider. Değerlileri seçer, aynı olayı birleştirir,
   3-8 kart yazar ve her karta kaynak numarası koyar. Kaynaksız kart atılır.
3. ZENGİNLEŞTİR: Ajan seçilen kartların makalelerini indirir, ikinci Gemini çağrısı
   detayları somut rakam, tarih ve şartlarla yeniden yazar.
4. `data/feed.json`: Kartlar 3 gün saklanır; son tarihi gelecekte olan kart kalır.
   Aynı kaynak linkini paylaşan eski kart güncellenir.

**Ajanlar:** ✈️ uçuş, 🏦 banka (az bilinen taktikler dahil), 🛒 alışveriş, 📉 ekonomi,
📈 borsa, 🌍 dünya/savaş, 🔥 gündem/Twitter.

**Model:** `gemini-3.5-flash`; 429 dönerse `gemini-3.5-flash-lite`. Anahtar:
`.env` veya `~/signalbot/.env`.

**Çalıştırma:** `BASLAT.bat` → http://127.0.0.1:5070. Sunucu açılınca son tarama
2 saatten eskiyse hemen tarar. "Şimdi tara" butonu `POST /api/scan` çağırır.
