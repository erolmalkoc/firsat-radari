"""Günün köşesi: her gün farklı söz, felsefe, bilim merakı, finans bilgisi, terim, para
taktiği ve (Vikipedi'den) tarihte bugün.

Gemini ile günde İKİ kez, sabah ve akşam üretilir (data/daily.json), son 60 günün konuları
tekrar etmesin diye yönergeye verilir. Günün haber başlıkları da verilir ki
bilgi güncel olaylara bağlansın.
"""
import json
import re
from datetime import datetime
from pathlib import Path

import agents as A

ROOT = Path(__file__).parent
FILE = ROOT / "data" / "daily.json"

PROMPT = """Sen "Fırsat Radarı"nın "Günün Köşesi" yazarısın. Okur: Türkiye'de yaşayan, meraklı \
bir genç yetişkin. Para ve borsayı öğrenmek istiyor ama felsefeyi, bilimi, uzayı, tarihi ve \
güzel sözleri de çok seviyor. Köşe her gün FARKLI, ÖĞRETİCİ ve keyifli olmalı — okur \
"bugün bunu öğrendim" demeli.

Aşağıda daha önce kullanılan konular var — BUNLARI TEKRARLAMA. Bugünün haber başlıkları \
da var: finans bilgisini mümkünse bugünün bir gelişmesine bağla.

KURALLAR
- soz: Gerçekten var olan, yaygın bilinen bir söz. Konusu her gün değişsin: hayat, \
bilgelik, cesaret, merak, zaman, mutluluk, öğrenme, para, disiplin. Filozof, bilim insanı, \
yazar, düşünür, Türk atasözü veya Mevlana/Yunus Emre gibi bizden isimler olabilir. Sahibinden \
emin değilsen "Atasözü" ya da "Anonim" yaz — asla yanlış kişiye mal etme. Yalnız hangi eserde ya da kayıtta geçtiğini bildiğin sözleri seç; internette \
Mevlana, Einstein, Konfüçyüs gibi isimlere yakıştırılan kaynağı belirsiz sözleri KULLANMA. \
Kendin söz uydurma.
- felsefe: Bir düşünürün tek bir fikrini anlat (Sokrates, Epiktetos, Seneca, Marcus Aurelius, \
Kant, Nietzsche, Spinoza, Camus, Farabi, İbn Haldun, Konfüçyüs, Lao Tzu ...). "fikir": \
fikrin adı/özü (kısa). "aciklama": 3-4 cümle, sade ve doğru. "hayata": bugün hayatta nasıl \
uygulanır, tek cümle somut öneri.
- merak: Bilim veya uzaydan ŞAŞIRTICI ama bilimsel olarak KESİNLEŞMİŞ bir gerçek \
(spekülasyon değil). "baslik" merak uyandırsın ama metinle BİREBİR doğru olsun — \
abartılı ya da yanıltıcı başlık yazma. "metin" 3-4 cümle, nasıl ve neden; bir rakam veya \
karşılaştırma içersin.
- bilgi: Bir finans/ekonomi kavramını 4-6 cümlede örnekle anlat. "ornek": somut bir hesap. \
HESAPLARI DİKKATLE YAP: mevduatta stopaj kesintisini (net/brüt), aylık-yıllık farkını ve \
enflasyonu doğru belirt; emin olmadığın vergi oranını yazma, "yaklaşık" de.
- terim: Kısa bir borsa/bankacılık terimi ve tek cümlelik açıklaması.
- taktik: Okurun bugün uygulayabileceği somut, yasal, az bilinen bir para taktiği; adım adım.
- tarihte: Sana verilen "TARİHTE BUGÜN" listesinden okura en ilginç/öğretici gelecek \
TEK olayı seç (bilim, keşif, icat, uzay, sanat, kültür, Türkiye'nin kuruluşu gibi dönüm \
noktaları tercih; savaş, katliam, terör ve felaketleri ancak listede başka uygun olay yoksa seç). Liste dışı olay UYDURMA. "yil" ve "olay" listedeki gibi; "neden" 1-2 \
cümle: neden önemli, bugüne etkisi. Liste boşsa null.
- Türkçe karakterleri BAŞLIKLAR dahil her yerde doğru kullan ("Ücret Artışı" doğru, "Ucret Artisi" yanlış); İngilizce kelime karıştırma. Yatırım tavsiyesi verme. \
Emoji kullanma.

ÇIKTI yalnızca JSON:
{"soz": {"metin": str, "sahibi": str, "eser": "sözün geçtiği eser; atasözüyse \"Atasözü\""},
 "felsefe": {"dusunur": str, "fikir": str, "aciklama": str, "hayata": str},
 "merak": {"baslik": str, "metin": str},
 "bilgi": {"baslik": str, "metin": str, "ornek": str},
 "terim": {"kelime": str, "anlam": str},
 "taktik": {"baslik": str, "metin": str},
 "tarihte": {"yil": str, "olay": str, "neden": str} | null}"""


def on_this_day(now):
    """Vikipedi'nin 'tarihte bugün' olayları (gerçek veri; köşe bunlardan seçer)."""
    try:
        import requests
        r = requests.get(f"https://tr.wikipedia.org/api/rest_v1/feed/onthisday/events/"
                         f"{now.month:02d}/{now.day:02d}",
                         headers={"User-Agent": "firsat-radari/1.0"}, timeout=20)
        return [f"{e.get('year')}: {e.get('text')}" for e in r.json().get("events", [])][:40]
    except Exception:
        return []


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"days": {}}


def today_key():
    """Sabah ve akşam bülteninin köşesi ayrıdır ("-aksam" sıralamada sabahtan sonra gelir)."""
    now = datetime.now(A.TR)
    return now.strftime("%Y-%m-%d") + ("-aksam" if now.hour >= 17 else "")


def latest():
    """Siteye: bugünün köşesi, yoksa (henüz üretilmediyse) en son köşe."""
    days = _load()["days"]
    return days[max(days)] if days else None


def _sade(t):
    return "".join(ch for ch in str(t).lower() if ch.isalnum())


def _turkce(out):
    """Her uzun metinde Türkçe harf var mı? (model bazen 'Ucret Artisi' gibi yazıyor)"""
    metinler = [out[k][a] for k, a in (("bilgi", "metin"), ("felsefe", "aciklama"),
                                       ("merak", "metin"), ("taktik", "metin"))]
    if re.search("[\u0400-\u04ff]", json.dumps(out, ensure_ascii=False)):  # araya karışan Kiril harf
        return False
    basliklar = "".join(out[k][a] for k, a in (("bilgi", "baslik"), ("felsefe", "fikir"),
                                               ("merak", "baslik"), ("taktik", "baslik")))
    if not any(h in basliklar for h in "çğışöüÇĞİŞÖÜ"):
        return False
    return all(sum(m.count(h) for h in "çğışöüÇĞİŞÖÜ") >= len(m) / 60 for m in metinler)


# Söz kaynaklı değilse kullanılacak atasözleri (yanlış kişiye yakıştırma riski yok)
ATASOZLERI = ["Damlaya damlaya göl olur.", "Bin bilsen de bir bilene danış.", "Ayağını yorganına göre uzat.",
              "Sakla samanı, gelir zamanı.", "Bugünün işini yarına bırakma.", "Acele işe şeytan karışır.",
              "İşleyen demir ışıldar.", "Dost kara günde belli olur.", "Akıl yaşta değil baştadır.",
              "Emek olmadan yemek olmaz.", "Ne ekersen onu biçersin.", "Taşıma suyla değirmen dönmez.",
              "Az veren candan, çok veren maldan.", "Sabreden derviş muradına ermiş.", "Üzüm üzüme baka baka kararır."]
# İnternette en çok uydurma söz yakıştırılan isimler
SUPHELI = ("einstein", "mevlana", "rumi", "konfüçyüs", "buda", "buddha", "gandhi", "twain", "şems", "churchill")


def _soz_guvenli(soz):
    ad = str(soz.get("sahibi", "")).lower()
    return bool(str(soz.get("eser") or "").strip()) and not any(x in ad for x in SUPHELI)


def get(cards=None, force=False):
    """Bugünün köşesini döner; yoksa üretir. Hata olursa None."""
    data = _load()
    key = today_key()
    if key in data["days"] and not force:
        return data["days"][key]
    used = []
    for d in sorted(data["days"])[-120:]:
        v = data["days"][d]
        used += [v["bilgi"]["baslik"], v["terim"]["kelime"], v["taktik"]["baslik"],
                 v["soz"]["metin"][:60]]
        if v.get("felsefe"):
            used += [f"{v['felsefe']['dusunur']}: {v['felsefe']['fikir']}"]
        if v.get("merak"):
            used += [v["merak"]["baslik"]]
        if v.get("tarihte"):
            used += [f"{v['tarihte']['yil']}: {v['tarihte']['olay']}"]
    heads = [c["title"] for c in sorted(cards or [], key=lambda c: -c["score"])[:15]]
    now = datetime.now(A.TR)
    user = (f"BUGÜN: {now:%d.%m.%Y}\n\nDAHA ÖNCE KULLANILANLAR (tekrarlama):\n- "
            + "\n- ".join(used or ["(yok)"])
            + "\n\nBUGÜNÜN HABER BAŞLIKLARI:\n- " + "\n- ".join(heads or ["(yok)"])
            + "\n\nTARİHTE BUGÜN (Vikipedi):\n- " + "\n- ".join(on_this_day(now) or ["(yok)"]))
    eski = {_sade(v["soz"]["metin"]) for v in data["days"].values()}
    try:
        out, _ = A.ask_gemini(PROMPT, user)
        # aynı söz geldiyse ya da Türkçe harfler düşmüşse (ş, ğ, ı...) bir kez daha iste
        if _sade(out["soz"]["metin"]) in eski or not _turkce(out):
            out, _ = A.ask_gemini(PROMPT, user + "\n\nTÜRKÇE HARFLERİ (ç, ğ, ı, ö, ş, ü) EKSİKSİZ YAZ. "
                                  "ŞU SÖZÜ KULLANMA: " + out["soz"]["metin"])
        for k in ("soz", "bilgi", "terim", "taktik", "felsefe", "merak"):
            assert isinstance(out.get(k), dict)
        if not _soz_guvenli(out["soz"]) or _sade(out["soz"]["metin"]) in eski:
            kalan = [a for a in ATASOZLERI if _sade(a) not in eski] or ATASOZLERI
            out["soz"] = {"metin": kalan[now.toordinal() % len(kalan)], "sahibi": "Atasözü"}
    except Exception as e:
        print(f"Günün köşesi üretilemedi: {e}", flush=True)
        return data["days"].get(key)
    data["days"][key] = out
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
