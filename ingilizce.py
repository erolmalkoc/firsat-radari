"""İngilizce köşesi: sabah 4 yeni orta-zor kelime, akşam mini tekrar testi.

Kelimeler data/ingilizce.json'da tarihleriyle durur. Tekrar aralıklıdır: öğrenildiği akşam,
sonra 3 ve 21 gün sonra yeniden sorulur (akşam en çok 12 kısa soru, hiçbiri atlanmaz).
"""
import json
import random
import re
from datetime import date, datetime
from pathlib import Path

import agents as A

FILE = Path(__file__).parent / "data" / "ingilizce.json"
SABAH = 4            # günlük yeni kelime
ARALIK = (0, 3, 21)

PROMPT = """Sen Türk öğrencilere İngilizce öğreten deneyimli bir öğretmensin. Bugün için 8 İngilizce \
kelime seç. Düzey ORTA-ZOR (B2-C1): haberlerde, iş hayatında, dizilerde ve sınavlarda sık geçen, \
gerçekten işe yarayan kelimeler. Çok kolay (happy, important) ya da kimsenin kullanmadığı süslü kelimeler OLMASIN. \
Fiil, sıfat, isim ve en az bir deyimsel fiil (phrasal verb) karışık olsun. "KULLANILANLAR" listesindekileri seçme.

- kelime: yalın hali, küçük harf (deyimsel fiilse iki kelime: "carry out").
- tur: "fiil" | "sıfat" | "isim" | "zarf" | "deyimsel fiil"
- okunus: Türkçe harflerle yaklaşık okunuş, vurgulu hece BÜYÜK ("rilAKtınt").
- anlam: en yaygın 1-2 Türkçe karşılık, kısa.
- cumle: kelimenin AYNEN bu haliyle geçtiği doğal, günlük bir İngilizce cümle (en çok 14 kelime).
- ceviri: cümlenin doğal Türkçesi.
- ipucu: akılda tutmaya yarayan tek cümle: sık birlikte kullanıldığı kelime, benzer kelimeyle farkı ya da \
sık yapılan hata. Köken UYDURMA.
- soru: kelimenin AYNEN geçtiği, ilkinden farklı ikinci bir İngilizce cümle; anlamı bağlamdan sezilebilsin.
Türkçe metinlerde Türkçe harfleri doğru yaz.

ÇIKTI yalnızca JSON: {"kelimeler": [{"kelime", "tur", "okunus", "anlam", "cumle", "ceviri", "ipucu", "soru"}]}"""

ALAN = ("kelime", "tur", "okunus", "anlam", "cumle", "ceviri", "ipucu", "soru")


def _yukle():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _gecer(kelime, cumle):
    return re.search(rf"\b{re.escape(kelime)}\b", cumle, re.I)


def _yeni(kayit, bugun):
    """Bugünün kelimeleri; daha önce seçildiyse aynıları döner."""
    var = [k for k in kayit if k["gun"] == bugun.isoformat()]
    if var:
        return var
    eski = {k["kelime"] for k in kayit}
    istek = "KULLANILANLAR: " + (", ".join(sorted(eski)) or "(yok)")
    out, _ = A._ask(PROMPT, istek)  # ask_gemini İngilizce cümleleri "harfi eksik Türkçe" sanıyor
    if A.harfsiz([str(k.get("ceviri", "")) + " " + str(k.get("ipucu", "")) for k in out.get("kelimeler") or []]):
        out, _ = A._ask(PROMPT, istek + "\n\nÇeviri ve ipuçlarını Türkçe harflerle (ç, ğ, ı, ö, ş, ü) yaz.")
    yeni = []
    for k in out.get("kelimeler") or []:
        if not isinstance(k, dict) or not all(isinstance(k.get(a), str) and k[a].strip() for a in ALAN):
            continue
        k = {a: k[a].strip() for a in ALAN}
        k["kelime"] = k["kelime"].lower()
        if k["kelime"] in eski or not _gecer(k["kelime"], k["cumle"]) or not _gecer(k["kelime"], k["soru"]):
            continue
        eski.add(k["kelime"])
        yeni.append({**k, "gun": bugun.isoformat()})
    # listede deyimsel fiil varsa biri mutlaka girsin
    yeni = sorted(yeni, key=lambda k: k is not next((x for x in yeni if " " in x["kelime"]), None))[:SABAH]
    if yeni:
        FILE.write_text(json.dumps(kayit + yeni, ensure_ascii=False, indent=1), encoding="utf-8")
    return yeni


def _test(kayit, bugun):
    """Bugün tekrar zamanı gelen kelimelerden dört şıklı sorular (şıklar kayıtlı anlamlardan)."""
    yas = lambda k: (bugun - date.fromisoformat(k["gun"])).days
    secilen = sorted([k for k in kayit if yas(k) in ARALIK], key=yas)
    rnd = random.Random(bugun.toordinal())
    sorular = []
    for k in secilen:
        kelimeler = lambda t: {w for w in re.findall(r"\w{3,}", A.sadelestir(t))}
        diger = [x for x in kayit if x["kelime"] != k["kelime"] and not kelimeler(x["anlam"]) & kelimeler(k["anlam"])]
        ayni_tur = [x for x in diger if x["tur"] == k["tur"]]
        havuz = list(dict.fromkeys(x["anlam"] for x in rnd.sample(ayni_tur, len(ayni_tur)) + rnd.sample(diger, len(diger))))
        if len(havuz) < 3:
            continue
        sik = havuz[:3] + [k["anlam"]]
        rnd.shuffle(sik)
        sorular.append({"kelime": k["kelime"], "cumle": k["soru"], "siklar": sik,
                        "dogru": sik.index(k["anlam"]), "yas": yas(k)})
    return sorular


def bolum(now=None):
    """{"yeni": [...]} (sabah) ya da {"test": [...]} (akşam); üretilemezse None."""
    now = now or datetime.now(A.TR)
    try:
        kayit = _yukle()
        if now.hour >= 17:
            test = _test(kayit, now.date())
            if test:
                return {"test": test}
        yeni = _yeni(kayit, now.date())
        return {"yeni": yeni} if yeni else None
    except Exception as e:
        print(f"İngilizce köşesi üretilemedi: {e}", flush=True)
        return None
