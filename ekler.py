"""Bültenin ek sayfaları.

- takvim(cards): sabah bülteni için önümüzdeki 10 günün son günleri ve olayları.
- pazar(): pazar akşamı bülteni için haftanın en önemli 10 gelişmesi + 5 soruluk mini test.
- hafta_kaydet(cards): gönderilen haberleri pazar özeti için 8 gün saklar (data/hafta.json).
"""
import difflib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import agents as A
import daily

HAFTA = Path(__file__).parent / "data" / "hafta.json"
AYLAR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül",
         "ekim", "kasım", "aralık"]
GUN = 10

TAKVIM_PROMPT = """Sana haber kartları verilecek. Kartlarda AÇIKÇA yazan, önümüzdeki günlere ait \
tarihli olayları çıkar: başvuru/kampanya son günü, halka arz talep toplama, temettü ödemesi, faiz ya da \
enflasyon açıklaması, indirim başlangıcı, maç/etkinlik, uzay fırlatması gibi.

KURALLAR
- Tarih kartın metninde yazmıyorsa ya da "son gün" olarak verilmemişse olayı ALMA. Tarih tahmin etme.
- Aynı olayı bir kez yaz. Okurun işine yaramayan ya da geçmiş olayı alma.
- "olay": geçmiş zaman kullanma; en fazla 70 karakter, somut ve Türkçe harfleri doğru ("Akbank faizsiz avans başvurusu bitiyor").
- "tur": "son" (son gün), "basla" (başlangıç) ya da "olay".

ÇIKTI yalnızca JSON: {"olaylar": [{"no": kart numarası, "tarih": "YYYY-MM-DD", "olay": str, "tur": str}]}"""

PAZAR_PROMPT = """Sen "Fırsat Radarı"nın pazar editörüsün. Sana haftanın haberleri [H1], [H2]... ve bu hafta \
okura öğretilen bilgiler [B1], [B2]... verilecek. YALNIZ bunları kullan; bilgi, rakam ya da tarih ekleme.

1. "ozet": Haftanın EN ÖNEMLİ 10 gelişmesi (daha az haber varsa daha az), önem sırasıyla. Konular dengeli \
olsun (ekonomi, dünya, bilim, teknoloji, fırsat); aynı olayı iki kez alma. "baslik": seçtiğin haberin başlığını AYNEN yaz.
2. "test": 5 soruluk, keyifli bir mini test. Sorular verilen metinlerden cevaplanabilmeli; en az 3'ü [B] \
bilgilerinden olsun (o kadar bilgi varsa). 4 şık, yalnız BİR doğru cevap. Her şıkkı tek tek kontrol et: aynı anlama gelen ya da o da doğru sayılabilecek ikinci bir şık OLMASIN. "aciklama" doğru cevabı öğreten tek cümle. \
Ezber rakam değil, anlaşılan fikir sorulsun. Doğru şıkkın yeri sorudan soruya değişsin.
Türkçe harfleri her yerde doğru yaz.

ÇIKTI yalnızca JSON:
{"ozet": [{"no": haber numarası, "baslik": str}],
 "test": [{"soru": str, "siklar": [str, str, str, str], "dogru": 0-3, "aciklama": str}]}"""


def _metin(c):
    return " ".join([c["title"], c.get("summary", ""), *c.get("details", [])]).lower()


def _tarih_var(c, d):
    """Olayın tarihi kartta gerçekten geçiyor mu? (uydurma tarihe karşı)"""
    if c.get("deadline") == d.strftime("%Y-%m-%d"):
        return True
    t = _metin(c).replace("i̇", "i")
    return bool(re.search(rf"(?<!\d){d.day}\s+{AYLAR[d.month - 1]}", t)
                or re.search(rf"(?<!\d)0?{d.day}[./]0?{d.month}(?!\d)", t))


GENEL = {"kampanya", "kampanyasi", "bitiyor", "sonu", "gunu", "firsat", "firsatlari", "indirim", "indirimi",
         "basliyor", "aralik", "ocak", "turkiye", "odemesi", "ucretsiz", "verisi", "aciklanacak", "icin"}


def _ayni_olay(a, b):
    """İki takvim satırı aynı şeyi mi anlatıyor? (en az iki ayırt edici ortak kelime)"""
    k = lambda t: {w for w in re.findall(r"\w{4,}", A.sadelestir(t)) if w not in GENEL}
    return len(k(a) & k(b)) >= 2


def takvim(cards, now=None):
    """[{tarih, olaylar: [{olay, tur, agent}]}] — tarihe göre sıralı; olay yoksa None."""
    now = now or datetime.now(A.TR)
    bugun, son = now.date(), now.date() + timedelta(days=GUN)
    cards = sorted(cards, key=lambda c: -c["score"])[:70]
    olaylar = []
    try:
        satir = [f"[{i}] {c['title']} — {c.get('summary', '')} {' '.join(c.get('details', []))[:420]}"
                 + (f" (son gün {c['deadline']})" if c.get("deadline") else "") for i, c in enumerate(cards, 1)]
        out, _ = A.ask_gemini(TAKVIM_PROMPT, f"BUGÜN: {bugun}\nSON TARİH: {son}\n\nKARTLAR:\n" + "\n".join(satir))
        for o in out.get("olaylar", []):
            try:
                c = cards[int(o["no"]) - 1]
                d = datetime.strptime(o["tarih"], "%Y-%m-%d").date()
            except (ValueError, KeyError, IndexError, TypeError):
                continue
            if bugun <= d <= son and _tarih_var(c, d) and o.get("olay"):
                olaylar.append({"tarih": d, "olay": str(o["olay"])[:90], "tur": o.get("tur"),
                                "agent": c["agent"], "id": c["id"], "puan": c["score"]})
    except Exception as e:
        print(f"Takvim olayları çıkarılamadı, yalnız son günler kullanılıyor: {e}", flush=True)
        for c in cards:
            if c.get("deadline") and bugun <= datetime.strptime(c["deadline"], "%Y-%m-%d").date() <= son:
                olaylar.append({"tarih": datetime.strptime(c["deadline"], "%Y-%m-%d").date(), "olay": c["title"],
                                "tur": "son", "agent": c["agent"], "id": c["id"], "puan": c["score"]})
    gunler, gorulen = {}, set()
    for o in sorted(olaylar, key=lambda o: (o["tarih"], -o["puan"])):
        k = (o["tarih"], o["id"])
        if any(_ayni_olay(o["olay"], x["olay"]) for x in gunler.get(o["tarih"], [])):
            continue
        if k in gorulen or len(gunler.get(o["tarih"], [])) >= 6:
            continue
        gorulen.add(k)
        gunler.setdefault(o["tarih"], []).append(o)
    return [{"tarih": d, "olaylar": v} for d, v in list(gunler.items())[:8]] or None


def _hafta():
    try:
        return json.loads(HAFTA.read_text(encoding="utf-8"))
    except Exception:
        return []


def hafta_kaydet(cards):
    now = datetime.now(A.TR)
    eski = [x for x in _hafta() if datetime.fromisoformat(x["at"]) > now - timedelta(days=8)]
    var = {x["id"] for x in eski}
    yeni = [{"id": c["id"], "agent": c["agent"], "score": c["score"], "title": c["title"],
             "summary": c.get("summary", ""), "learn": c.get("learn", ""), "at": now.isoformat()}
            for c in cards if c["id"] not in var]
    HAFTA.write_text(json.dumps(eski + yeni, ensure_ascii=False, indent=1), encoding="utf-8")


def pazar(cards=(), now=None):
    """Haftanın özeti + mini test; olmazsa None. cards: bu bültenin henüz arşivlenmemiş haberleri."""
    now = now or datetime.now(A.TR)
    bas = now - timedelta(days=7)
    hafta = {x["id"]: x for x in _hafta() if datetime.fromisoformat(x["at"]) > bas}
    hafta.update({c["id"]: c for c in cards})
    h = sorted(hafta.values(), key=lambda c: -c["score"])[:80]
    if len(h) < 5:
        return None
    bilgi = []
    for k, v in daily._load()["days"].items():
        if k[:10] > bas.strftime("%Y-%m-%d"):
            bilgi += [f"{v['bilgi']['baslik']}: {v['bilgi']['metin']}", f"{v['terim']['kelime']}: {v['terim']['anlam']}"]
            if v.get("felsefe"):
                bilgi.append(f"{v['felsefe']['dusunur']}, {v['felsefe']['fikir']}: {v['felsefe']['aciklama']}")
            if v.get("merak"):
                bilgi.append(f"{v['merak']['baslik']}: {v['merak']['metin']}")
    bilgi += [c["learn"] for c in h if c.get("learn")][:15]
    try:
        out, _ = A.ask_gemini(PAZAR_PROMPT, "HAFTANIN HABERLERİ:\n" + "\n".join(
            f"[H{i}] ({c['agent']}, puan {c['score']}) {c['title']} — {c.get('summary', '')}" for i, c in enumerate(h, 1))
            + "\n\nÖĞRETİLEN BİLGİLER:\n" + "\n".join(f"[B{i}] {b}" for i, b in enumerate(bilgi[:45], 1)))
        # model numarayı karıştırabiliyor → haberi başlığından bul, metni kayıtlı karttan al
        ozet, basliklar = [], [A.sadelestir(c["title"]) for c in h]
        for o in out.get("ozet", [])[:12]:
            m = difflib.get_close_matches(A.sadelestir(o.get("baslik", "")), basliklar, n=1, cutoff=0.6)
            if not m:
                continue
            c = h[basliklar.index(m[0])]
            if len(ozet) < 10 and not any(c["title"] == x["baslik"] or _ayni_olay(c["title"], x["baslik"]) for x in ozet):
                ozet.append({"agent": c["agent"], "baslik": c["title"], "neden": c.get("summary", "")[:200]})
        test = [{"soru": str(t["soru"]), "siklar": [str(x) for x in t["siklar"]], "dogru": int(t["dogru"]),
                 "aciklama": str(t.get("aciklama", ""))}
                for t in out.get("test", [])[:5]
                if len(t.get("siklar") or []) == 4 and str(t.get("dogru")) in "0123" and t.get("soru")]
        return {"ozet": ozet, "test": test} if len(ozet) >= 3 else None
    except Exception as e:
        print(f"Pazar özeti üretilemedi: {e}", flush=True)
        return None
