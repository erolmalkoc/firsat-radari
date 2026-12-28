"""Tarama sonrası son editör: aynı konuyu tek habere indirir, harfleri onarır, PDF'e gireceği seçer.

- temizle(feed): aynı olayı anlatan kartları birleştirir (feed yerinde değişir); önceki bültenlerde
  gitmiş, yeni bilgi taşımayan kartları döndürür (çağıran "gönderildi" diye işaretler).
- harfler(cards): Türkçe harfleri düşmüş başlık/cümleleri onarır.
- ayir(cards): PDF için (tam sayfa haberler, "Kısa kısa" listesi).
"""
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import agents as A

TAM_SAYFA = 22   # tam anlatılan haber sayısı; kalanı "Kısa kısa"ya gider
BOLUM = 3        # bir bölümden en çok tam haber (kart kampanyaları hariç)

PROMPT = """Sen bir haber editörüsün. Sana haber ÇİFTLERİ verilecek; her çiftte A ve B var. Okur aynı \
şeyi iki kez okumak istemiyor. Her çift için karar ver:

- "ayni": A ile B AYNI olayı, kararı, kampanyayı ya da veriyi mi anlatıyor? Farklı şirketlerin/bankaların \
haberleri, aynı ülkenin ya da şirketin iki ayrı olayı, farklı ürünler AYNI DEĞİLDİR → false. Emin değilsen false.
- "yeni_bilgi": B, A'da olmayan önemli bir gelişme, karar ya da güncel rakam içeriyor mu? Emin değilsen true.

Her çifti tek tek cevapla, atlama. ÇIKTI yalnızca JSON:
{"cevaplar": [{"no": 1, "konu_a": "en çok 4 kelime", "konu_b": "en çok 4 kelime", "ayni": false, "yeni_bilgi": true}]}"""

GRUP_BOYU = 30  # tek istekte sorulan çift


def _kok(c):
    """Karttaki ayırt edici kelime kökleri (ilk 5 harf) ve sayılar."""
    t = A.sadelestir(c["title"] + " " + c.get("summary", ""))
    return {w[:5] for w in re.findall(r"[a-z]\w{3,}|\d[\d.,]*\d", t)}


def _ciftler(yeniler, digerleri, df, en_cok):
    """Nadir kelimeleri ortak olan kart çiftleri, en benzerden başlayarak."""
    out, gorulen = [], set()
    for a in digerleri:
        for b in yeniler:
            k = frozenset((a["id"], b["id"]))
            if len(k) < 2 or k in gorulen:
                continue
            gorulen.add(k)
            ortak = _kok(a) & _kok(b)
            puan = sum(1 / df[w] for w in ortak if df[w] <= 12)
            if len(ortak) >= 3 and puan >= 0.35:
                out.append((puan, a, b))
    return [(a, b) for _, a, b in sorted(out, key=lambda x: -x[0])[:en_cok]]


def _sor(ciftler):
    """[(ayni, yeni_bilgi)] — cevabı gelmeyen çift 'farklı' sayılır."""
    m = lambda c: f"{c['title']} — {c.get('summary', '')[:180]}"
    out, _ = A.ask_gemini(PROMPT, "\n\n".join(f"ÇİFT {i}\nA: {m(a)}\nB: {m(b)}" for i, (a, b) in enumerate(ciftler, 1)))
    cevap = [(False, True)] * len(ciftler)
    for c in out.get("cevaplar") or []:
        try:
            n = int(c["no"])
        except (ValueError, KeyError, TypeError):
            continue
        if 1 <= n <= len(ciftler):
            cevap[n - 1] = (c.get("ayni") is True, c.get("yeni_bilgi") is not False)
    return cevap


def temizle(feed, gonderilmemis, gecmis):
    """feed["cards"] içindeki aynı olayları birleştirir. Döner: (silinen sayısı, tekrar eden kartlar)."""
    live = [c for c in feed["cards"] if A.is_fresh(c)]
    canli, yeni_id = {c["id"] for c in live}, {c["id"] for c in gonderilmemis}
    gecmis = [g for g in gecmis if g["id"] not in canli]
    df = Counter(w for c in live + gecmis for w in _kok(c))
    ic = _ciftler(live, live, df, 60)
    dis = _ciftler([c for c in live if c["id"] in yeni_id], gecmis, df, 60)
    hepsi = ic + dis
    if not hepsi:
        return 0, []
    parca = [hepsi[i:i + GRUP_BOYU] for i in range(0, len(hepsi), GRUP_BOYU)]
    with ThreadPoolExecutor(2) as ex:
        cevap = [x for p in ex.map(_sor, parca) for x in p]
    silinen, tekrar = set(), []
    for (a, b), (ayni, _) in zip(ic, cevap):
        if not ayni or {a["id"], b["id"]} & silinen:
            continue
        ana, ek = sorted((a, b), key=lambda c: (c["score"], len(c.get("details") or []), bool(c.get("image"))), reverse=True)
        var = {s["link"] for s in ana["sources"]}
        ana["sources"] += [s for s in ek["sources"] if s["link"] not in var]
        silinen.add(ek["id"])
    for (_, b), (ayni, yeni_bilgi) in zip(dis, cevap[len(ic):]):
        if ayni and not yeni_bilgi and b["id"] not in silinen and b not in tekrar:
            tekrar.append(b)
    feed["cards"] = [c for c in feed["cards"] if c["id"] not in silinen]
    return len(silinen), tekrar


def _supheli(t):
    return isinstance(t, str) and len(t) >= 25 and t.count(" ") >= 3 and not re.search("[çğışöüÇĞİŞÖÜ]", t)


def harfler(cards):
    """Türkçe harfsiz metinleri tek istekle onarır; harf dışında değişen satır kabul edilmez."""
    yer = []
    for c in cards:
        if c.get("harf_ok"):
            continue
        yer += [(c, k, None) for k in ("title", "summary", "learn") if _supheli(c.get(k))]
        yer += [(c, "details", i) for i, d in enumerate(c.get("details") or []) if _supheli(d)]
    al = lambda c, k, i: c[k] if i is None else c[k][i]
    n = 0
    if yer:
        out, _ = A._ask(A.HARF_PROMPT, json.dumps({"metinler": [al(*y) for y in yer]}, ensure_ascii=False))
        yeni = out.get("metinler") if isinstance(out, dict) else None
        if isinstance(yeni, list) and len(yeni) == len(yer):
            for (c, k, i), t in zip(yer, yeni):
                if isinstance(t, str) and t != al(c, k, i) and A.sadelestir(t) == A.sadelestir(al(c, k, i)):
                    if i is None:
                        c[k] = t
                    else:
                        c[k][i] = t
                    n += 1
    for c in cards:
        c["harf_ok"] = True
    return n


def ayir(cards, tam=TAM_SAYFA):
    """(tam sayfa, kısa) — her bölümün en iyisi mutlaka tam girer, kalan yer puana göre dolar."""
    sira = sorted(cards, key=lambda c: -c["score"])
    sayi, secilen = {}, []
    for c in sira:
        if c["agent"] not in sayi and c["score"] >= 5:
            sayi[c["agent"]] = 1
            secilen.append(c)
    for c in sira:
        if len(secilen) >= tam:
            break
        if c not in secilen and c["score"] >= 5 and sayi.get(c["agent"], 0) < (6 if c["agent"] == "kart" else BOLUM):
            sayi[c["agent"]] = sayi.get(c["agent"], 0) + 1
            secilen.append(c)
    return secilen, [c for c in sira if c not in secilen]
