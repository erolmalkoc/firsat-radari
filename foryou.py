"""'Bugün ilgini çekebilir' — ilgi alanlarına göre kişisel seçki.

Her tam taramadan sonra canlı kartlar arasından 4-6 tanesini seçer ve her biri için
'neden ilgini çeker' cümlesi yazar (tek Gemini çağrısı). Sonuç feed["for_you"]'da durur.
"""
from datetime import datetime, timezone

import agents as A
import settings

PROMPT = """Sen okurun kişisel editörüsün. Okurun adı ve ilgi alanları aşağıda. Bugünün haber \\
kartları arasından okurun EN ÇOK ilgisini çekecek ve ona EN ÇOK değer katacak 4-6 kartı seç.

KURALLAR
- Çeşitlilik: hepsi aynı kategoriden olmasın; para/fırsat ile bilgi/merak dengesi kur.
- Takip listesindeki bir HİSSEYLE doğrudan ilgili kart (hisse fiyatı, KAP, hedef fiyat, \
temettü, bilanço) veya kaçırılmaması gereken (son günü yakın) fırsat varsa öne al. Bir bankanın \
müşteri kampanyası o bankanın hissesiyle ilgili DEĞİLDİR — "takip listendeki" deme.
- "neden": okura adıyla değil "sen" diye hitap eden TEK cümle, en fazla 140 karakter; kartın \\
okura özel neden önemli/ilginç olduğunu söyle (ör. "Takip ettiğin TSKB için hedef fiyat \\
değişti; portföyünü etkileyebilir."). Karttaki bilgiyi aşma, uydurma.
- "selam": okura adıyla hitap eden, günün genel havasını özetleyen sıcak TEK cümle \\
(en fazla 160 karakter). "Günaydın/iyi akşamlar" gibi saat selamı YAZMA (site kendisi \
ekliyor); doğrudan günün özüyle başla. Abartı ve emoji yok.
- Türkçe karakterleri doğru kullan.

ÇIKTI yalnızca JSON: {"selam": str, "secimler": [{"no": kart numarası, "neden": str}]}"""


def make(cards):
    """Kişisel seçkiyi üretir; olmazsa None."""
    st = settings.load()
    prof = st["profile"]
    cards = sorted(cards, key=lambda c: -c["score"])[:60]
    if len(cards) < 3:
        return None
    names = {a["id"]: a["name"] for a in A.AGENTS}
    lines = [f"[{i}] ({names.get(c['agent'], c['agent'])}, puan {c['score']}"
             + (f", son gün {c['deadline']}" if c.get("deadline") else "")
             + f") {c['title']} — {c['summary']}" for i, c in enumerate(cards, 1)]
    user = (f"OKUR: {prof['name']}\nİLGİ ALANLARI: {', '.join(prof['interests'])}\n"
            f"BORSA TAKİP LİSTESİ: {', '.join(st['watchlist'])}\n"
            f"BUGÜN: {datetime.now(A.TR):%d.%m.%Y %A}\n\nKARTLAR:\n" + "\n".join(lines))
    try:
        out, _ = A.ask_gemini(PROMPT, user)
        picks = []
        for p in out.get("secimler", [])[:6]:
            i = int(p["no"]) - 1
            if 0 <= i < len(cards) and cards[i]["id"] not in [x["id"] for x in picks]:
                picks.append({"id": cards[i]["id"], "neden": str(p.get("neden", ""))[:200]})
        if not picks:
            return None
        return {"at": datetime.now(timezone.utc).isoformat(), "name": prof["name"],
                "selam": str(out.get("selam", ""))[:240], "picks": picks}
    except Exception as e:
        print(f"Kişisel seçki üretilemedi: {e}", flush=True)
        return None
