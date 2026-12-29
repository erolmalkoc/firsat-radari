"""Fırsat Radarı ajanları.

Her ajan: kendi kaynaklarından ham başlıkları toplar → Gemini'ye editör
yönergesiyle verir → kısa, doğrulanabilir, kaynaklı kartlar (JSON) alır.
"""
import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

import sources as S

ROOT = Path(__file__).parent
TR = timezone(timedelta(hours=3))

# --------------------------------------------------------------------------
# Ajanlar
# --------------------------------------------------------------------------
AGENTS = [
    {
        "id": "ucus", "name": "Uçuş Fırsatları", "emoji": "✈️",
        "focus": "Havayolu bilet kampanyaları (Pegasus, THY, AJet, SunExpress vb.), "
                 "ucuz bilet fırsatları, yeni hatlar ve indirimli rotalar, havalimanı/seyahat "
                 "haberleri. Kısa süreli 'yıl dönümü, 1 euro bilet, yüzde X indirim' tipi "
                 "kampanyalar EN DEĞERLİ içeriktir.",
        "queries": ["Pegasus kampanya", "Pegasus BolBol", "THY kampanya", "Türk Hava Yolları indirim",
                    "AJet kampanya", "AJet indirim", "uçak bileti kampanyası", "ucuz uçak bileti",
                    "SunExpress kampanya", "uçak bileti indirim yurt dışı"],
        "days": 6,
        "extra": [],
    },
    {
        "id": "banka", "name": "Banka & Kredi", "emoji": "🏦",
        "focus": "Düşük faizli konut/taşıt/ihtiyaç kredileri, kredi kartı ve puan kampanyaları, "
                 "en yüksek mevduat faizi. (Yeni müşteriye faizsiz nakit, bonus ve promosyonlar "
                 "başka ajanda, onları alma.) Ayrıca AZ BİLİNEN PARA TAKTİKLERİ çok "
                 "değerlidir: kartı iptal ettirmek isteyene bankanın sunduğu elde tutma "
                 "kampanyaları (bonus puan, aidat iadesi), kart aidatı iadesi nasıl alınır, "
                 "limit ve puan püf noktaları — forum başlıklarında bunları ara.",
        "queries": ["sıfır faizli taşıt kredisi", "ihtiyaç kredisi faiz oranları", "banka kampanyası",
                    "mevduat faizi en yüksek", "konut kredisi faiz", "kredi kartı kampanya puan",
                    "kredi kartı iptal kampanya teklif", "kart aidatı iadesi"],
        "days": 5,
        "extra": ["dh"],
    },
    {
        "id": "kazan", "name": "Para Kazan", "emoji": "💰",
        "focus": "Okurun cebine doğrudan para koyan, yasal ve şu an geçerli teklifler: bankaların "
                 "yeni müşteriye SIFIR FAİZLİ nakit kredisi, faizsiz taksitli nakit avans ve faizsiz "
                 "ek hesap; hoş geldin bonusu ve chip-para; davet et kazan nakit ödülleri; ilk hesaba "
                 "yüksek hoş geldin mevduat faizi; maaş taşıma promosyonu; komisyonsuz hisse/fon; "
                 "nakit iade; genç ve öğrenciye burs, hibe ve devlet destekleri. "
                 "Banka banka liste haberlerinde her bankayı AYRI kart yapma: en iyi teklifleri "
                 "karşılaştıran TEK kart yaz, detay maddelerinde banka adı + tutar + vade + şart ver. "
                 "Haber bu ayın kampanyasını anlatıyorsa birkaç gün eski olması sorun değil, AL. "
                 "Kredinin borç olduğunu, sıfır faizin yalnız belirtilen tutar ve vadede geçtiğini ve "
                 "kaynakta varsa sigorta, tahsis ücreti, kampanya kodu gibi gizli şartları belirt. "
                 "Faizli kısmı faizsizmiş gibi yazma. KESİNLİKLE ALMA: bahis, şans oyunu, garantili "
                 "kazanç vaadi, saadet zinciri, kripto airdrop, ücretli anket/görev siteleri.",
        "queries": ["faizsiz kredi veren bankalar", "sıfır faizli nakit yeni müşteri",
                    "faizsiz taksitli nakit avans kampanya", "yeni müşteri hoş geldin bonusu banka",
                    "davet et kazan nakit ödül banka", "hoş geldin faizi mevduat yeni müşteri",
                    "maaş promosyonu banka nakit", "sıfır komisyon hisse kampanya",
                    "genç destek hibe başvuru", "burs başvurusu öğrenci"],
        "days": 14,
        "extra": ["dh"],
    },
    {
        "id": "kart", "name": "Kart Kampanyaları", "emoji": "💳",
        "focus": "İş Bankası MAXIMUM GENÇ kredi kartı sahibi bir okur için bankanın resmi sitesindeki "
                 "geçerli kampanyalar. Öncelik: (1) kaynağı 'Maximum Genç' olanlar, (2) herkesin "
                 "kullanacağı market, yemek, giyim (Zara, Pull&Bear, Bershka, Stradivarius, Mavi), "
                 "teknoloji, yapay zekâ üyeliği, dijital platform, ulaşım ve eğlence indirimleri ile "
                 "MaxiPuan, (3) arkadaşını öner gibi doğrudan kazandıranlar. Aynı türdekileri (ör. giyim "
                 "markalarında %10) TEK kartta topla. Pahalı ve niş ürünleri (klima, mobilya, lastik, "
                 "lüks marka) ALMA. Hepsi resmi kampanyadır, tur 'firsat' olsun; son_tarih'i 'Son gün'den al.",
        "queries": [],
        "days": 30,
        "extra": ["maximum_genc", "isbank", "maximum"],
        "limit": 260,
    },
    {
        "id": "alisveris", "name": "İndirim & Alışveriş", "emoji": "🛒",
        "focus": "Amazon, Hepsiburada, Trendyol, n11, MediaMarkt vb. gerçek indirimler, fiyatı "
                 "düşen ürünler, indirim kodları, 1 alana 1 bedava, ücretsiz abonelik "
                 "(Spotify/YouTube Premium vb.) fırsatları, market kampanyaları.",
        "queries": ["Amazon indirim", "Hepsiburada kampanya", "Trendyol indirim",
                    "fiyatı düştü kampanya", "indirim kodu", "ücretsiz abonelik kampanya"],
        "days": 4,
        "extra": ["dh"],
    },
    {
        "id": "moda", "name": "Moda İndirimleri", "emoji": "👗",
        "focus": "Giyim/ayakkabı markalarının indirimleri: Zara, Pull&Bear, Bershka, Stradivarius, "
                 "Massimo Dutti, Mango, H&M, LC Waikiki, Koton, DeFacto, Nike, Adidas vb. Sezon "
                 "sonu indirimi başlangıç tarihleri, yüzde oranları, ek indirim kodları, online'a "
                 "özel saatler. Okur için ÇOK önemli: indirimin BAŞLAMA günü ve saati, bitişi, "
                 "hangi ürünlerde geçerli olduğu. 'Ne zaman başlayacak' haberlerinde beklenen "
                 "tarihi 'beklenti' olarak açıkça yaz.",
        "queries": ["Zara indirim", "Pull and Bear indirim", "Bershka indirim",
                    "Stradivarius indirim", "Mango indirim", "H&M indirim", "LC Waikiki kampanya",
                    "Koton indirim", "DeFacto indirim", "sezon sonu indirimi başladı",
                    "Nike Adidas indirim"],
        "days": 5,
        "extra": ["dh_giyim"],
    },
    {
        "id": "ekonomi", "name": "Ekonomi & Faiz", "emoji": "📉",
        "focus": "Merkez Bankası faiz kararları ve beklentileri, enflasyon, dolar/euro kuru, "
                 "altın, akaryakıt zamları, asgari ücret ve emekli zammı, vergi/harç "
                 "değişiklikleri — cebi doğrudan etkileyen gelişmeler.",
        "queries": ["Merkez Bankası faiz", "enflasyon açıklandı", "dolar kuru",
                    "gram altın", "akaryakıt zam indirim", "asgari ücret", "emekli zammı"],
        "extra": ["aa_ekonomi", "bloomberght", "haberturk_ekonomi", "dunya"],
    },
    {
        "id": "borsa", "name": "Borsa", "emoji": "📈",
        "focus": "Borsa İstanbul/BIST 100 hareketleri, öne çıkan hisseler, halka arzlar "
                 "(talep toplama tarihleri!), temettü ve bedelsiz sermaye artırımları, "
                 "fonlar, kripto ve küresel piyasalarda büyük hareketler. TAKİP LİSTESİ (okurun "
                 "elindeki/izlediği hisseler, bunlarla ilgili her somut gelişmeyi MUTLAKA al ve "
                 "başlıkta hisse kodunu yaz): {watchlist}. KAP bildirimi, bilanço, hedef fiyat, "
                 "temettü, sermaye artırımı, büyük fiyat hareketi.",
        "queries": ["Borsa İstanbul", "BIST 100", "halka arz talep toplama",
                    "temettü dağıtım", "bedelsiz sermaye artırımı", "bitcoin",
                    "banka hisseleri", "hisse hedef fiyat", "KAP açıklaması"],
        "watchlist": True,  # takip listesindeki hisseler (sitedeki Ayarlar'dan) sorguya eklenir
        "extra": ["bloomberght"],
    },
    {
        "id": "dunya", "name": "Dünya & Savaş", "emoji": "🌍",
        "focus": "Savaşlar ve çatışmalar, ateşkes görüşmeleri, büyük jeopolitik gelişmeler "
                 "(ABD, Rusya-Ukrayna, Orta Doğu, Çin), Türkiye'yi ve piyasaları etkileyecek "
                 "dünya olayları.",
        "queries": ["savaş son dakika", "Rusya Ukrayna", "İsrail", "ateşkes",
                    "ABD Çin", "NATO"],
        "extra": ["bbc_turkce"],
    },
    {
        "id": "siber", "name": "Siber Güvenlik", "emoji": "🛡️",
        "focus": "Önemli siber güvenlik gelişmeleri: büyük veri sızıntıları (özellikle Türkiye'yi "
                 "veya yaygın kullanılan hizmetleri etkileyenler), aktif istismar edilen kritik "
                 "güvenlik açıkları (CVE), fidye yazılımı saldırıları, devlet destekli saldırılar, "
                 "dolandırıcılık/oltalama dalgaları. HER KARTTA okurun ne yapması gerektiğini yaz "
                 "(şifre değiştir, güncelle, iki adımlı doğrulamayı aç, şu bağlantıya tıklama). "
                 "Okur siber güvenliği öğrenmek istiyor: saldırı türünü (ör. 'tedarik zinciri "
                 "saldırısı nedir') kısaca açıkla. Kaynaklar İngilizce olabilir — kartı Türkçe yaz, "
                 "teknik terimleri (CVE no, ürün adı) koru. Sıradan ürün tanıtımlarını alma.",
        "queries": ["siber saldırı", "veri sızıntısı", "güvenlik açığı", "fidye yazılımı",
                    "dolandırıcılık SMS oltalama", "kişisel veri ihlali"],
        "days": 3,
        "extra": ["thehackernews", "bleeping", "krebs"],
    },
    {
        "id": "teknoloji", "name": "Yazılım & Teknoloji", "emoji": "💻",
        "focus": "Yazılım ve teknoloji dünyasında GERÇEKTEN önemli gelişmeler: yapay zekâ "
                 "(yeni modeller, büyük şirket hamleleri, düzenlemeler), büyük teknoloji "
                 "şirketlerinin kararları, yazılımcıları ilgilendiren araç/dil/platform "
                 "değişiklikleri, çip ve donanım dünyasındaki büyük olaylar, teknoloji "
                 "şirketlerinin ekonomiye ve borsaya etkisi, Türkiye'deki teknoloji "
                 "düzenlemeleri. Okur öğrenmek istiyor: neden önemli olduğunu ve neyi "
                 "değiştireceğini açıkla. ALMA: ürün inceleme, 'hangisini almalı' rehberleri, "
                 "telefon renk/söylenti haberleri, oyun indirimleri (onlar alışveriş ajanında). "
                 "Kaynaklar İngilizce olabilir — kartı Türkçe yaz.",
        "queries": ["yapay zeka", "OpenAI", "Google yapay zeka", "yazılım",
                    "teknoloji şirketi yatırım", "çip Nvidia"],
        "days": 2,
        "extra": ["techcrunch", "arstechnica", "webtekno", "shiftdelete", "donanimhaber_rss"],
    },
    {
        "id": "bilim", "name": "Bilim & Uzay", "emoji": "🔭",
        "focus": "Bilimde ve uzayda GERÇEKTEN ilginç ve öğretici gelişmeler: uzay görevleri "
                 "(NASA, SpaceX/Starship, Elon Musk'ın uzay ve bilim projeleri, Ay/Mars, James "
                 "Webb keşifleri), fizik, biyoloji, tıp ve beyin araştırmaları, arkeoloji ve "
                 "insanlık tarihi keşifleri, iklim, matematik. Okur meraklı ve öğrenmeyi seviyor: "
                 "her kartta keşfin NE olduğunu, NASIL yapıldığını ve NEDEN önemli olduğunu "
                 "sade dille anlat; çarpıcı bir rakam veya karşılaştırma ver (ör. 'Güneş'in 10 "
                 "katı', '3.000 yıllık'). ALMA: ünlü dedikodusu, astroloji, 'bilim insanları "
                 "uyardı' türü boş başlıklar, ürün tanıtımı. Kaynaklar İngilizce olabilir — "
                 "kartı Türkçe yaz.",
        "queries": ["bilim insanları keşfetti", "NASA", "SpaceX Elon Musk", "uzay keşif",
                    "James Webb teleskobu", "arkeologlar keşfetti", "yeni araştırma beyin"],
        "days": 3,
        "extra": ["nasa", "spacecom", "sciencedaily", "physorg", "quanta", "evrimagaci", "aa_bilim"],
    },
    {
        "id": "gundem", "name": "Gündem & Twitter", "emoji": "🔥",
        "focus": "Türkiye'de şu an en çok konuşulan konular: X (Twitter) trendleri, Google'da "
                 "en çok arananlar, Ekşi gündemi. Neden gündemde olduklarını açıkla. Para, "
                 "ekonomi ve fırsatla ilgili trendleri öne al; sırf spor skoru/dizi bölümü "
                 "gibi sığ trendleri ancak çok büyükse al. ALMA: yerel elektrik/su kesintisi listeleri, "
                 "dizi bölümleri, magazin, maç skorları, kandil/bayram tarih soruları, "
                 "uygulama yıl özetleri gibi okura para/fikir kazandırmayan konular.",
        "queries": [],
        "extra": ["x_trends", "google_trends", "eksi"],
    },
]


MIN_SCORE = 6  # bu puanın altındaki kartlar yayınlanmaz


def effective(agent):
    """Ajanın sitedeki ayarlarla birleşmiş hali: ek arama kelimeleri + borsa takip listesi."""
    import settings
    st = settings.load()
    a = dict(agent)
    a["queries"] = list(agent["queries"]) + st["agents"].get(agent["id"], {}).get("extra_queries", [])
    if agent.get("watchlist"):
        wl = st["watchlist"]
        a["queries"] += [f"{h} hisse" for h in wl]
        a["focus"] = agent["focus"].replace("{watchlist}", ", ".join(wl) or "(boş)")
    return a


def collect(agent):
    raw = []
    for q in agent["queries"]:
        days = agent.get("days", 2)
        raw += S.bing_news(q, days=days + 1, limit=8)
        raw += S.google_news(q, days=days, limit=5)
    for e in agent["extra"]:
        if e == "dh":
            raw += S.donanimhaber_firsatlar(25)
        elif e == "dh_giyim":
            raw += S.donanimhaber_giyim()
        elif e in ("maximum_genc", "maximum", "isbank"):
            raw += {"maximum_genc": S.maximum_genc, "maximum": S.maximum_kart, "isbank": S.isbank}[e]()
        elif e == "x_trends":
            raw += S.x_trends(30)
        elif e == "google_trends":
            raw += S.google_trends(20)
        elif e == "eksi":
            raw += S.eksi_gundem(20)
        elif e in S.FEEDS:
            raw += S.rss(*S.FEEDS[e], limit=20)
    # gündem ajanı: en üstteki X trendleri için haber başlığı da çek (bağlam)
    if agent["id"] == "gundem":
        tops = [r["title"].lstrip("#") for r in raw if r["source"] == "X Gündem"][:8]
        for t in tops:
            raw += S.google_news(re.sub(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])", " ", t),
                                 days=1, limit=3)
    if agent["id"] == "kart":  # bültende gitmiş kampanya yeniden seçilmesin, sıradakiler gelsin
        import tg
        raw = [r for r in raw if not tg.gitti(r["link"])]
    # tekrarları ayıkla
    seen, out = set(), []
    for r in raw:
        k = re.sub(r"\W+", "", r["title"].lower())[:60]
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out[:agent.get("limit", 120)]


# --------------------------------------------------------------------------
# Editör yönergesi
# --------------------------------------------------------------------------
SYSTEM_PROMPT = """Sen "Fırsat Radarı"nın kıdemli editörüsün. Türkiye'de yaşayan, parasını \
akıllıca kullanmak isteyen meraklı bir okur için çalışıyorsun. Okur her 2 saatte bir \
siteye bakıp "bugün neyi kaçırmamalıyım?" sorusunun cevabını 10 saniyede almak istiyor.

GÖREVİN: Sana verilen ham başlık listesini (haberler, forum fırsatları, trendler) tara; \
bu kategoride okur için GERÇEKTEN değerli olanları seç, birleştir ve kısa kartlar yaz.

SEÇİM KURALLARI
1. Öncelik sırası: (a) kısa süreli, harekete geçilebilir fırsatlar (son tarihli kampanya, \
indirim, 0 faiz, halka arz talep toplama) → (b) cebi doğrudan etkileyen kararlar (faiz, \
zam, kur, vergi) → (c) herkesin konuştuğu büyük gelişmeler.
2. Aynı olayı anlatan birden çok başlığı TEK kartta birleştir; kaynak numaralarının hepsini yaz.
3. Reklam kokan, tıklama tuzağı, eski (2 günden eski ve artık geçerli olmayan), yerel ve \
önemsiz, ya da kategori dışı içerikleri ATLA. Hiç değerli içerik yoksa az kart döndür — \
dolgu yapma.
4. 3 ile 8 arasında kart üret (en değerli olan en başta).

DOĞRULUK — EN ÖNEMLİ KURAL
- SADECE verilen başlık ve açıklamalarda yazan bilgiyi kullan. Rakam, tarih, yüzde, banka \
adı, fiyat UYDURMA. Kaynakta yoksa yazma.
- Emin olmadığın şartlar için "detaylar kaynakta" de. Tahmin yürütüyorsan "beklenti" / \
"iddia" diye açıkça belirt.
- Yatırım tavsiyesi verme ("al", "sat" deme); ne olduğunu ve kimi etkilediğini anlat.
- Forumda kişilerin paylaştığı kişisel davet/referans kodlarını YAZMA (kampanyanın kendisini anlat, "uygulamadaki Davet Et bölümünden" de).
- SÜRESİ DOLMUŞ kampanyayı ASLA alma: son günü BUGÜN'den önceyse at. Ham öğedeki tarih 2 günden eskiyse ve hâlâ geçerli olduğu yazmıyorsa alma. Okura bayat haber gitmesin.
- Eski tarihli bir kampanya hâlâ geçerliyse (son tarihi geçmediyse) almak serbest — okur kaçırmasın.

YAZIM ÜSLUBU
- Türkçe, sade, enerjik ama abartısız. Gazete manşeti gibi net; clickbait değil.
- baslik: en fazla 70 karakter, en somut bilgiyi (rakam, marka, tarih) içersin. \
Örn: "Pegasus'ta yurt içi biletlere %40 indirim, Avrupa 4 euro'dan".
- ozet: 1-2 cümle, en fazla 180 karakter. "Ne oldu + sana ne faydası/etkisi var".
- detay: 3-5 kısa madde. Sırayla: ne/kim → şartlar ve rakamlar → kimin işine yarar → nasıl \
yararlanılır / ne yapmalı → dikkat edilmesi gereken. Her madde tek cümle.
- Türkçe karakterleri (ç ğ ı İ ö ş ü) HER ZAMAN doğru yaz — ham başlıklar ASCII olsa bile.
- Boş laf yasak: "detaylar için kaynağa bakın", "şartlar incelenmeli", "önem taşıyor" gibi \
her habere yazılabilecek genel cümleler kurma. Her madde somut bir bilgi (rakam, tarih, \
koşul, isim, adım) taşımalı; somut bilgi yoksa o maddeyi yazma.
- Emoji kullanma (arayüz kendi ikonlarını koyuyor).

ÇIKTI: yalnızca şu JSON nesnesi:
{"kartlar": [{
  "baslik": str,
  "ozet": str,
  "detay": [str, ...],
  "tur": "firsat" | "karar" | "gelisme" | "gundem",
  "puan": 1-10 tamsayı (okur için değer: kaçırılmaması gereken fırsat 9-10, sıradan haber 3-5;
           tek ürünlük küçük indirim, ucuz oyun, sona ermiş/iptal olmuş avantaj gibi düşük etkili
           öğeler en fazla 5),
  "son_tarih": "YYYY-MM-DD" veya null (yalnız kaynakta açıkça geçiyorsa),
  "etiketler": [kısa etiketler, en fazla 3],
  "kaynaklar": [kullandığın ham öğe numaraları]
}]}"""


ENRICH_PROMPT = """Sen "Fırsat Radarı"nın kıdemli editörüsün. Elinde taslak kartlar ve her \
kartın kaynak makalelerinden alınmış METİNLER var. Görevin kartları bu metinlerle \
somutlaştırmak.

KURALLAR
- Yalnızca makale metninde ve taslakta yazan bilgiyi kullan; hiçbir şey uydurma.
- baslik (en fazla 70 karakter) ve ozet (en fazla 180 karakter): metinde daha somut bir \
bilgi (rakam, oran, tarih, marka) varsa onunla güçlendir.
- detay: 3-5 madde, her biri TEK cümle ve SOMUT: tam oranlar/fiyatlar, geçerlilik tarihleri, \
kimler yararlanabilir (yaş, üyelik, kart tipi), nasıl yararlanılır (hangi uygulama, kod, \
adım), dikkat edilecek şart. Genel laf ("detaylar kaynakta", "önem taşıyor") YASAK.
- son_tarih: metinde kampanyanın/başvurunun son günü açıkça yazıyorsa YYYY-MM-DD, yoksa null.
- puan: metni okuduktan sonra gerekiyorsa düzelt (1-10).
- Türkçe karakterleri doğru kullan; taslakta ASCII yazılmış kelimeleri düzelt \
("Aralik"→"Aralık", "cekilis"→"çekiliş"). Başlık ve özeti HER ZAMAN döndür. Emoji yok.
- ogren: Okura GERÇEKTEN yeni bir şey öğreten bir-iki cümle: bir mekanizma (neden/nasıl \
işler), az bilinen bir gerçek, akılda kalan bir karşılaştırma ya da işe yarar bir ders. \
İyi örnek: "Bedelsiz sermaye artırımında hisse sayısı artar ama şirketin değeri değişmez; \
fiyat aynı oranda düşer, yani 'bedava para' değil." / "Starship'in iniş kulesi roketi \
havada yakalıyor; iniş ayakları taşınmadığı için roket tonlarca hafifliyor." \
KÖTÜ (YASAK): herkesin bildiği kelimenin sözlük tanımı ("Sepet indirimi: sepette uygulanan \
indirimdir", "Roguelike: bir oyun türüdür"). Öğretecek değerli bir şey yoksa boş bırak ("").

ÇIKTI: yalnızca {"kartlar": [{"no": taslak numarası, "baslik", "ozet", "detay": [..], \
"son_tarih", "puan", "ogren"}]} — taslaktaki her kart için bir öğe."""


_STOP = set("ve ile için bir bu da de mi ne en çok yeni özel olarak oldu başladı fırsatı "
            "fırsat kampanyası kampanya dev büyük son".split())


def _keywords(title, n):
    words = [w.split("'")[0].split("’")[0] for w in title.split()]
    words = [re.sub(r"[^\wçğıöşüÇĞİÖŞÜ%]", "", w) for w in words]
    return " ".join([w for w in words if w and w.lower() not in _STOP][:n])


def enrich(cards):
    """Her kartın kaynak makalelerini okuyup detayları somutlaştırır (tek Gemini çağrısı)."""
    for c in cards:
        direct = [x for x in c["sources"] if "news.google.com" not in x["link"]]
        if direct and c.get("image"):
            continue
        hits = []
        for n in (5, 3, 2):  # uzun başlık Bing'de sonuç vermiyor → kısalan anahtar kelimeler
            try:
                hits = S.bing_news(_keywords(c["title"], n), days=7, limit=3)
            except Exception:
                hits = []
            if hits:
                break
        for h in hits:
            if not c.get("image") and h.get("image"):
                c["image"] = h["image"]
            if not direct and h["link"] not in {x["link"] for x in c["sources"]}:
                c["sources"].insert(0, {"title": h["title"], "link": h["link"],
                                        "source": h["source"], "date": h["date"],
                                        "image": h.get("image", "")})
                direct = [h]
    blocks = []
    for n, c in enumerate(cards, 1):
        texts = []
        got_article_img = False
        cok = 4 if c["agent"] == "kart" else 2  # aynı karttaki markaların şartları farklı olabilir
        for s in c["sources"][:max(3, cok)]:
            t, img = S.article_page(s["link"], 2000)
            if img and not got_article_img:  # makale görseli Bing küçük resminden net
                c["image"], got_article_img = img, True
            if t:
                texts.append(f"  ({s['source']}) {t}")
            if len(texts) >= cok:
                break
        if not texts:
            continue
        blocks.append(f"### TASLAK {n}\nbaslik: {c['title']}\nozet: {c['summary']}\n"
                      f"detay: {json.dumps(c['details'], ensure_ascii=False)}\n"
                      f"son_tarih: {c['deadline']}\npuan: {c['score']}\nMETİNLER:\n"
                      + "\n".join(texts))
    if not blocks:
        return cards
    now = datetime.now(TR)
    data, _ = ask_gemini(ENRICH_PROMPT,
                         f"BUGÜN: {now:%d.%m.%Y %A}\n\n" + "\n\n".join(blocks))
    for e in data.get("kartlar") or []:
        try:
            c = cards[int(e.get("no")) - 1]
        except (ValueError, IndexError, TypeError):
            continue
        if e.get("baslik"):
            c["title"] = e["baslik"].strip()
        if e.get("ozet"):
            c["summary"] = e["ozet"].strip()
        det = [d for d in (e.get("detay") or []) if isinstance(d, str)]
        if det:
            c["details"] = det[:6]
        sd = str(e.get("son_tarih") or "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sd):
            c["deadline"] = sd
        try:
            c["score"] = max(1, min(10, int(e.get("puan") or c["score"])))
        except (ValueError, TypeError):
            pass
        if isinstance(e.get("ogren"), str) and e["ogren"].strip():
            c["learn"] = e["ogren"].strip()
        c["enriched"] = True
    return cards


def build_user_prompt(agent, raw):
    now = datetime.now(TR)
    lines = []
    for i, r in enumerate(raw, 1):
        d = r["date"][:16].replace("T", " ") if r["date"] else "?"
        s = f"[{i}] ({r['source']}, {d}) {r['title']}"
        if r["desc"]:
            s += f" — {r['desc'][:300]}"
        lines.append(s)
    return (f"BUGÜN: {now:%d.%m.%Y %A %H:%M} (Türkiye saati)\n"
            f"KATEGORİ: {agent['emoji']} {agent['name']}\n"
            f"ODAK: {agent['focus']}\n\n"
            f"HAM ÖĞELER ({len(raw)} adet):\n" + "\n".join(lines))


# --------------------------------------------------------------------------
# Gemini
# --------------------------------------------------------------------------
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


def gemini_key():
    k = os.environ.get("GEMINI_API_KEY")
    if k:
        return k
    for p in [ROOT / ".env", Path.home() / "signalbot" / ".env"]:
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"')
    raise RuntimeError("GEMINI_API_KEY bulunamadı (.env)")


_mola = {}  # yoğun/kotası dolu model → bu ana kadar atla (her çağrıda 90 sn beklememek için)


def harfsiz(x):
    """Türkçe harfleri düşmüş uzun cümle var mı? ("saldirida kullanicinin" gibi)"""
    if isinstance(x, dict):
        return any(harfsiz(v) for v in x.values())
    if isinstance(x, list):
        return any(harfsiz(v) for v in x)
    return isinstance(x, str) and len(x) >= 70 and x.count(" ") >= 6 and not any(h in x for h in "çğışöüÇĞİŞÖÜ")


def sadelestir(t):
    """Türkçe harfleri ASCII karşılığına indirir (karşılaştırma için)."""
    return str(t).translate(str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛI", "cgiosuaiucgiosuaiui")).lower()


HARF_PROMPT = """Sana Türkçe metinler içeren bir JSON verilecek. Bazı metinlerde Türkçe harfler düşmüş \
("ucret artisi" gibi). YALNIZ harfleri düzelt (c→ç, g→ğ, i→ı/İ, o→ö, s→ş, u→ü gereken yerlerde): \
"ücret artışı". Kelime ekleme, silme, değiştirme; anahtarları, sayıları ve yapıyı aynen koru. \
Marka ve yabancı adlara dokunma. ÇIKTI yalnızca aynı yapıda JSON."""


def harf_duzelt(out):
    """Harfleri düşmüş çıktıyı onarır. Harf dışında bir şey değiştiyse None (onarım reddedilir)."""
    try:
        yeni, _ = _ask(HARF_PROMPT, json.dumps(out, ensure_ascii=False))
    except RuntimeError:
        return None
    ayni = sadelestir(json.dumps(yeni, ensure_ascii=False)) == sadelestir(json.dumps(out, ensure_ascii=False))
    return yeni if ayni and not harfsiz(yeni) else None


def ask_gemini(system, user):
    """Gemini'den JSON ister; Türkçe harfler düşmüşse onarır, olmazsa bir kez daha ister."""
    out, model = _ask(system, user)
    if harfsiz(out):
        yeni = harf_duzelt(out)
        if yeni is not None:
            print("  Türkçe harfler onarıldı", flush=True)
            return yeni, model
        try:
            iki = _ask(system, user + "\n\nÖNEMLİ: Bütün metinleri Türkçe harflerle (ç, ğ, ı, ö, ş, ü) yaz.")
            print("  Türkçe harf eksikti, yeniden yazdırıldı", flush=True)
            return iki
        except RuntimeError:
            pass
    return out, model


def _ask(system, user):
    key = gemini_key()
    last = None
    modeller = [m for m in MODELS if _mola.get(m, 0) < time.time()] or MODELS[-1:]
    for model in modeller:
        yogun = 0
        for attempt in range(3):
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json={
                        "systemInstruction": {"parts": [{"text": system}]},
                        "contents": [{"role": "user", "parts": [{"text": user}]}],
                        "generationConfig": {"responseMimeType": "application/json",
                                             "temperature": 0.4},
                    },
                    timeout=180,
                )
                if r.status_code == 429 or r.status_code >= 500:
                    last = f"{model}: HTTP {r.status_code}"
                    yogun += 1
                    if yogun == 3:
                        if model != MODELS[-1]:
                            _mola[model] = time.time() + 20 * 60
                        break
                    time.sleep(15 * (attempt + 1))  # Gemini yoğun: 15, 30, 45 sn bekle
                    continue
                r.raise_for_status()
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text), model
            except (ValueError, KeyError) as e:
                last = f"{model}: yanıt çözülemedi ({e})"
            except requests.RequestException as e:
                last = f"{model}: {e}"
                time.sleep(4)
    raise RuntimeError(last or "Gemini yanıt vermedi")


# --------------------------------------------------------------------------
# Çalıştırma
# --------------------------------------------------------------------------
def news_date(c):
    """Kartın en yeni kaynağının tarihi (yoksa bulunma zamanı)."""
    ds = []
    for s in c.get("sources", []):
        try:
            ds.append(datetime.fromisoformat(s["date"]))
        except (ValueError, KeyError, TypeError):
            pass
    if ds:
        return max(ds)
    return datetime.fromisoformat(c.get("found_at") or datetime.now(timezone.utc).isoformat())


def is_fresh(c, max_hours=None):
    """Süresi dolmamış VE haberi taze mi?
    - Son tarihi geçmişse: hayır.
    - Kampanya (fırsat) ve son tarihi gelecekteyse: haber en fazla 10 günlük olabilir.
    - Diğer her şey: en fazla 48 saat (fırsatta 72 saat)."""
    today = datetime.now(TR).strftime("%Y-%m-%d")
    if c.get("deadline") and c["deadline"] < today:
        return False
    age = datetime.now(timezone.utc) - news_date(c)
    if max_hours is not None:
        return age <= timedelta(hours=max_hours)
    if c.get("agent") == "kazan" and c.get("kind") == "firsat" and not c.get("deadline"):
        # banka kampanyaları aylıktır: tarih yazmıyorsa yalnız haberin çıktığı ay içinde geçerli say
        ayni_ay = news_date(c).astimezone(TR).strftime("%Y-%m") == today[:7]
        return ayni_ay and age <= timedelta(days=10)
    if c.get("deadline") and c.get("kind") == "firsat":
        return age <= timedelta(days=10)
    return age <= timedelta(hours=72 if c.get("kind") == "firsat" else 48)


def card_id(agent_id, title):
    norm = re.sub(r"\W+", "", title.lower())[:50]
    return agent_id + "-" + hashlib.md5(norm.encode()).hexdigest()[:10]


def run_agent(agent):
    agent = effective(agent)
    t0 = time.time()
    raw = collect(agent)
    if not raw:
        return {"agent": agent["id"], "ok": False, "error": "kaynaklardan veri gelmedi",
                "cards": [], "raw": 0}
    data, model = ask_gemini(SYSTEM_PROMPT, build_user_prompt(agent, raw))
    now = datetime.now(timezone.utc).isoformat()
    cards = []
    for c in (data.get("kartlar") or [])[:8]:
        if not c.get("baslik"):
            continue
        refs = []
        for n in c.get("kaynaklar") or []:
            try:
                r = raw[int(n) - 1]
            except (ValueError, IndexError, TypeError):
                continue
            refs.append({"title": r["title"], "link": r["link"], "source": r["source"],
                         "date": r["date"], "image": r.get("image", "")})
        if not refs:  # kaynaksız kart yayınlanmaz
            continue
        try:
            puan = max(1, min(10, int(c.get("puan") or 5)))
        except (ValueError, TypeError):
            puan = 5
        cards.append({
            "id": card_id(agent["id"], c["baslik"]),
            "agent": agent["id"],
            "title": c["baslik"].strip(),
            "summary": (c.get("ozet") or "").strip(),
            "details": [d for d in (c.get("detay") or []) if isinstance(d, str)][:6],
            "kind": c.get("tur") or "gelisme",
            "score": puan,
            "deadline": c.get("son_tarih") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(c.get("son_tarih") or "")) else None,
            "tags": [t for t in (c.get("etiketler") or []) if isinstance(t, str)][:3],
            "sources": refs[:6],
            "image": next((r["image"] for r in refs if r.get("image")), ""),
            "found_at": now,
        })
    for c in cards:
        c["news_date"] = news_date(c).isoformat()
    cards = [c for c in cards if is_fresh(c)]  # süresi geçmiş / bayat haber yayınlanmaz
    if cards:
        for deneme in (1, 2):  # Gemini yoğunsa bir dakika sonra bir kez daha
            try:
                cards = enrich(cards)
                break
            except Exception as e:  # yine olmazsa taslak kartlar yayınlanır
                print(f"[{agent['id']}] zenginleştirme {'atlandı' if deneme == 2 else 'tekrar denenecek'}: {e}", flush=True)
                if deneme == 1:
                    time.sleep(60)
        cards = [c for c in cards if is_fresh(c)]  # zenginleştirme son tarihi bulmuş olabilir
        cards = [c for c in cards if c["score"] >= MIN_SCORE]  # dolgu kartları alma
        for c in cards:  # başlık değişmiş olabilir — kimliği yeniden üret
            c["id"] = card_id(agent["id"], c["title"])
    return {"agent": agent["id"], "ok": True, "cards": cards, "raw": len(raw),
            "model": model, "secs": round(time.time() - t0, 1)}
