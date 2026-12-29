"""PDF bülten tasarımı (renkli, görselli, öğretici). report.py bunu kullanır."""
import html
from datetime import datetime

import agents as A
import secki

# Canlı kategori renkleri: (ana renk, ikinci renk) → şerit degradesi
PALETTE = {
    "ucus": ("#0284c7", "#22d3ee"), "banka": ("#059669", "#a3e635"), "kazan": ("#b45309", "#fbbf24"),
    "kart": ("#a21caf", "#e879f9"),
    "alisveris": ("#ea580c", "#facc15"), "moda": ("#db2777", "#f9a8d4"),
    "ekonomi": ("#4f46e5", "#a78bfa"), "borsa": ("#047857", "#34d399"),
    "dunya": ("#b91c1c", "#fb923c"), "gundem": ("#9333ea", "#f472b6"),
    "siber": ("#0f766e", "#2dd4bf"), "teknoloji": ("#1d4ed8", "#60a5fa"),
    "bilim": ("#4338ca", "#a78bfa"),
}
KIND = {"firsat": "FIRSAT", "karar": "KARAR", "gelisme": "GELİŞME", "gundem": "GÜNDEM"}
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül",
         "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

e = lambda s: html.escape(str(s or ""))


def days_left(dl):
    if not dl:
        return None
    try:
        return (datetime.strptime(dl, "%Y-%m-%d").date() - datetime.now(A.TR).date()).days
    except ValueError:
        return None


def dl_chip(c):
    n = days_left(c.get("deadline"))
    if n is None or n < 0 or n > 60:  # uzak tarihler "son gün" değil
        return ""
    txt = "BUGÜN SON GÜN" if n == 0 else "YARIN SON GÜN" if n == 1 else f"{n} GÜN KALDI"
    return f'<span class="dl {"urgent" if n <= 2 else ""}">⏳ {txt}</span>'


def agent_of(c):
    return next((a for a in A.AGENTS if a["id"] == c["agent"]),
                {"id": c["agent"], "emoji": "•", "name": c["agent"]})


def visual(c, shrink, cls=""):
    ag = agent_of(c)
    c1, c2 = PALETTE.get(ag["id"], ("#475569", "#94a3b8"))
    label = (c.get("tags") or [""])[0] or ag["name"]
    ph = (f'<div class="ph" style="background:radial-gradient(circle at 78% 18%,{c2} 0,transparent 55%),'
          f'linear-gradient(135deg,{c1},#0f172a)"><span>{ag["emoji"]}</span><b>{e(label)}</b></div>')
    data = shrink(c["image"]) if c.get("image") else ""
    img = f'<img src="{data}">' if data else ""
    return f'<div class="vis {cls}">{ph}{img}</div>'


def card(c, shrink):
    ag = agent_of(c)
    c1, c2 = PALETTE.get(ag["id"], ("#475569", "#94a3b8"))
    details = "".join(f"<li>{e(d)}</li>" for d in (c.get("details") or [])[:3 if c.get("learn") else 4])
    learn = (f'<div class="learn"><b>💡 Öğren</b>{e(c["learn"])}</div>' if c.get("learn") else "")
    src = ", ".join(dict.fromkeys(s["source"] for s in c.get("sources", [])[:3]))
    link = c["sources"][0]["link"] if c.get("sources") else ""
    return f"""<div class="card" style="--c1:{c1};--c2:{c2}">
  {visual(c, shrink)}
  <div class="body"><div class="bas">
    <div class="meta"><span class="kind">{KIND.get(c.get('kind'), 'HABER')}</span>{dl_chip(c)}
      <span class="score {'hot' if c['score'] >= 8 else ''}">{'🔥 ' if c['score'] >= 9 else ''}{c['score']}/10</span></div>
    <h3>{e(c['title'])}</h3>
    <p class="sum">{e(c['summary'])}</p></div>
    <ul>{details}</ul>
    {learn}
    <div class="src">Kaynak: <a href="{e(link)}">{e(src)}</a></div>
  </div>
</div>"""


def kisa_bolum(cards):
    """Tam sayfa ayrılmayan haberler: başlık + tek cümle + bağlantı."""
    if not cards:
        return ""
    sira = [a["id"] for a in A.AGENTS]
    satir = ""
    for c in sorted(cards, key=lambda c: (sira.index(c["agent"]) if c["agent"] in sira else 99, -c["score"])):
        ag, link = agent_of(c), c["sources"][0]["link"] if c.get("sources") else ""
        satir += f"""<div class="kk" style="--c1:{PALETTE.get(c['agent'], ('#475569',))[0]}">
          <div class="tcat">{ag['emoji']} {e(ag['name'])} {dl_chip(c)}</div><h3>{e(c['title'])}</h3>
          <p>{e(c.get('summary'))}</p><div class="src"><a href="{e(link)}">Habere git ↗</a></div></div>"""
    return f"""<section class="sec" style="--c1:#334155;--c2:#94a3b8"><div class="band"><span class="em">⚡</span>
      <h2>Kısa kısa</h2><span class="n">{len(cards)}</span></div>{satir}</section>"""


def corner_page(corner):
    if not corner:
        return ""
    b, t, k = corner["bilgi"], corner["terim"], corner["taktik"]
    extra_top = extra_bottom = ""
    if corner.get("felsefe"):
        f = corner["felsefe"]
        extra_top = (f'<div class="kutu felsefe" style="--k:#4c1d95"><div class="tag">🏛 GÜNÜN FİKRİ · {e(f["dusunur"])}</div>'
                     f'<h3>{e(f["fikir"])}</h3><p>{e(f["aciklama"])}</p>'
                     f'<div class="hayata"><b>Hayata geçir:</b> {e(f.get("hayata"))}</div></div>')
    boxes = []
    if corner.get("merak"):
        m = corner["merak"]
        boxes.append(f'<div class="kutu merak" style="--k:#4338ca"><div class="tag">🔭 BİLİM MERAKI</div><h3>{e(m["baslik"])}</h3><p>{e(m["metin"])}</p></div>')
    if corner.get("tarihte"):
        h = corner["tarihte"]
        boxes.append(f'<div class="kutu tarih" style="--k:#b45309"><div class="tag">📜 TARİHTE BUGÜN</div><h3>{e(h["yil"])}</h3>'
                     f'<p><b>{e(h["olay"])}</b></p><p>{e(h.get("neden"))}</p></div>')
    if boxes:
        extra_bottom = "".join(boxes)
    return f"""<section class="corner">
  <div class="ctitle"><span>🎓</span><div><h2>Günün Köşesi</h2><p>Her gün yeni bir fikir, bir merak, bir bilgi</p></div></div>
  {extra_top}
  <div class="kutu bilgi" style="--k:#6d28d9">
    <div class="tag">📚 BUNU BİLİYOR MUYDUN?</div>
    <h3>{e(b['baslik'])}</h3>
    <p>{e(b['metin'])}</p>
    <div class="ornek"><b>🧮 Örnek hesap</b>{e(b.get('ornek'))}</div>
  </div>
    <div class="kutu terim" style="--k:#0e7490"><div class="tag">🔤 GÜNÜN TERİMİ</div><h3>{e(t['kelime'])}</h3><p>{e(t['anlam'])}</p></div>
    <div class="kutu taktik" style="--k:#15803d"><div class="tag">💰 PARA TAKTİĞİ</div><h3>{e(k['baslik'])}</h3><p>{e(k['metin'])}</p></div>
  {extra_bottom}
</section>"""


def ing_page(ing):
    """İngilizce köşesi: sabah yeni kelimeler, akşam tekrar testi (cevaplar ayrı sayfada)."""
    if not ing:
        return ""
    bas = lambda h, p: (f'<div class="ctitle"><span>🗣</span><div><h2>{h}</h2><p>{p}</p></div></div>')
    if ing.get("yeni"):
        kutu = "".join(f"""<div class="kel"><div class="kb"><h3>{e(k['kelime'])}</h3><i>{e(k['tur'])}</i></div>
          <div class="ok">🔊 {e(k['okunus'])}</div><div class="an">{e(k['anlam'])}</div>
          <p class="en">{e(k['cumle'])}</p><p class="tr">{e(k['ceviri'])}</p>
          <div class="ip">💡 {e(k['ipucu'])}</div></div>""" for k in ing["yeni"])
        return (f'<section class="corner">{bas(str(len(ing["yeni"])) + " Yeni Kelime", "Sesli oku; akşam bülteninde soracağım")}'
                f'{kutu}</section>')
    harf = "ABCD"
    ne = lambda y: "bu sabahtan" if y == 0 else "dünden" if y == 1 else f"{y} gün önceden"
    soru = "".join(f"""<div class="soru"><h3>{i}. <u>{e(s['kelime'])}</u> ne demek?</h3><p class="en">{e(s['cumle'])}</p>
        <div class="sik">{''.join(f'<span><b>{harf[j]}</b>{e(x)}</span>' for j, x in enumerate(s['siklar']))}</div></div>"""
                   for i, s in enumerate(ing["test"], 1))
    cevap = "".join(f"<p><b>{i}. {harf[s['dogru']]}</b> · {e(s['kelime'])}: {e(s['siklar'][s['dogru']])} <small>({ne(s['yas'])})</small></p>"
                    for i, s in enumerate(ing["test"], 1))
    return (f'<section class="corner">{bas("Kelime Testi", "Bakmadan cevapla, cevaplar sonraki sayfada")}{soru}'
            f'<div class="cevap"><h2>✅ Kelime testi cevapları</h2>{cevap}</div></section>')


def takvim_page(gunler):
    """Sabah bülteni: önümüzdeki günlerin son günleri ve olayları."""
    if not gunler:
        return ""
    bugun = datetime.now(A.TR).date()
    ad = {a["id"]: a for a in A.AGENTS}
    etiket = {"son": ("SON GÜN", "#dc2626"), "basla": ("BAŞLIYOR", "#16a34a")}
    html = ""
    for g in gunler:
        d = g["tarih"]
        n = (d - bugun).days
        ne = "BUGÜN" if n == 0 else "YARIN" if n == 1 else f"{n} GÜN SONRA"
        satir = ""
        for o in g["olaylar"]:
            t, renk = etiket.get(o.get("tur"), ("", ""))
            satir += (f'<div class="olay"><span>{ad.get(o["agent"], {}).get("emoji", "•")}</span><p>{e(o["olay"])}'
                      + (f'<i style="background:{renk}">{t}</i>' if t else "") + "</p></div>")
        html += (f'<div class="gun{" acil" if n <= 1 else ""}"><div class="gt"><b>{d.day}</b>{AYLAR[d.month - 1]} '
                 f'<small>{GUNLER[d.weekday()]}</small><em>{ne}</em></div><div class="go">{satir}</div></div>')
    return f"""<section class="corner">
  <div class="ctitle"><span>📅</span><div><h2>Bu Hafta Kaçırma</h2><p>Son günler ve takvimdeki önemli olaylar</p></div></div>
  {html}
</section>"""


def pazar_page(p):
    """Pazar akşamı: haftanın özeti ve mini test."""
    if not p:
        return ""
    ad = {a["id"]: a for a in A.AGENTS}
    ozet = "".join(
        f'<div class="hf" style="--c1:{PALETTE.get(o["agent"], ("#475569",))[0]}"><b>{i}</b><div>'
        f'<h3>{ad.get(o["agent"], {}).get("emoji", "")} {e(o["baslik"])}</h3><p>{e(o["neden"])}</p></div></div>'
        for i, o in enumerate(p["ozet"], 1))
    out = f"""<section class="corner">
  <div class="ctitle"><span>🗓️</span><div><h2>Haftanın Özeti</h2><p>Bu haftanın en önemli {len(p["ozet"])} gelişmesi</p></div></div>
  {ozet}
</section>"""
    if p.get("test"):
        soru = "".join(
            f'<div class="soru"><h3>{i}. {e(t["soru"])}</h3><div class="sik">'
            + "".join(f'<span><b>{"ABCD"[j]}</b>{e(s)}</span>' for j, s in enumerate(t["siklar"])) + "</div></div>"
            for i, t in enumerate(p["test"], 1))
        cevap = "".join(f'<p><b>{i}-{"ABCD"[t["dogru"]]}</b> {e(t["aciklama"])}</p>' for i, t in enumerate(p["test"], 1))
        out += f"""<section class="corner">
  <div class="ctitle"><span>🧠</span><div><h2>Mini Test</h2><p>Bu hafta ne öğrendin? Cevaplar sonraki sayfada</p></div></div>
  {soru}<div class="cevap"><div class="ctitle"><span>✅</span><div><h2>Cevaplar</h2></div></div>{cevap}</div>
</section>"""
    return out


def build(cards, title_time, corner, shrink, for_you=None, takvim=None, pazar=None, ing=None):
    now = datetime.now(A.TR)
    date_str = f"{now.day} {AYLAR[now.month - 1]} {now.year} · {GUNLER[now.weekday()]} · {title_time}"
    live = sorted(cards, key=lambda c: (-c["score"], days_left(c.get("deadline")) or 99))
    top = live[:3]
    # kişisel seçki varsa kapakta "..., bugün ilgini çekebilir"
    picks = []
    if for_you:
        byid = {c["id"]: c for c in (for_you.get("cards") or [])}
        picks = [(byid[p["id"]], p["neden"]) for p in for_you["picks"] if p["id"] in byid][:4]
    firsat_n = sum(1 for c in live if c.get("kind") == "firsat")
    urgent_n = sum(1 for c in live if (n := days_left(c.get("deadline"))) is not None and n <= 3)

    quote = ""
    if corner:
        quote = (f'<div class="quote"><p>“{e(corner["soz"]["metin"])}”</p>'
                 f'<span>— {e(corner["soz"]["sahibi"])}</span></div>')
    items = picks or [(c, "") for c in top]
    top_html = "".join(f"""<div class="t" style="--c1:{PALETTE.get(c['agent'], ('#475569',))[0]}">
        {visual(c, shrink, 'small')}<div><div class="tcat">{agent_of(c)['emoji']} {e(agent_of(c)['name'])}</div>
        <h3>{e(c['title'])}</h3>{f'<div class="why">💬 {e(why)}</div>' if why else ''}{dl_chip(c)}</div></div>""" for c, why in items)
    head = (f"👋 {e(for_you['name'])}, bugün ilgini çekebilir" if picks else "🔥 Bu bültenin en önemlileri")
    hello = f'<div class="hello">{e(for_you.get("selam"))}</div>' if picks and for_you.get("selam") else ""

    chips = "".join(
        f'<span class="chip" style="background:{PALETTE[a["id"]][0]}">{a["emoji"]} {e(a["name"])} '
        f'<b>{sum(1 for c in live if c["agent"] == a["id"])}</b></span>'
        for a in A.AGENTS if a["id"] in PALETTE and any(c["agent"] == a["id"] for c in live))

    tam, kisa = secki.ayir(live)
    secs = []
    for ag in A.AGENTS:
        cs = [c for c in tam if c["agent"] == ag["id"]]
        if not cs:
            continue
        c1, c2 = PALETTE.get(ag["id"], ("#475569", "#94a3b8"))
        body = "".join(card(c, shrink) for c in cs)
        secs.append(f"""<section class="sec" style="--c1:{c1};--c2:{c2}">
          <div class="band"><span class="em">{ag['emoji']}</span><h2>{e(ag['name'])}</h2>
          <span class="n">{len(cs)}</span></div>{body}</section>""")

    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="cover">
  <div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>
  <div class="logo">📡 FIRSAT RADARI</div>
  <h1>Kaçırma<br><span>Bülteni</span></h1>
  <div class="date">{e(date_str)}</div>
  <div class="stats">
    <div class="stat s1"><b>{len(live)}</b>yeni başlık</div>
    <div class="stat s2"><b>{firsat_n}</b>fırsat</div>
    <div class="stat s3"><b>{urgent_n}</b>yakında bitiyor</div>
  </div>
  {quote}
  <div class="chips">{chips}</div>
</div>
<div class="cover">
  <h2>{head}</h2>{hello}
  <div class="top3">{top_html}</div>
</div>
{corner_page(corner)}
{ing_page(ing)}
{pazar_page(pazar)}{takvim_page(takvim)}
<div class="page">{''.join(secs)}{kisa_bolum(kisa)}
<div class="disc">Fırsat Radarı · {e(date_str)} · Haber/forum/sosyal medya kaynaklarından yapay zekâ ile özetlenir. Yatırım tavsiyesi değildir.</div></div>
<script>{SIGDIR}</script>
</body></html>"""


# Sayfaya az farkla sığmayan haberi hafifçe küçültür (en çok %14), ikiye bölünmesin
SIGDIR = """
const mm = 96 / 25.4, bos = (235 - 14) * mm - 4;
document.querySelectorAll('.card').forEach((k) => {
  const b = k.previousElementSibling;
  const yer = bos - (b && b.classList.contains('band') ? b.offsetHeight + 4 * mm : 0);
  const h = k.getBoundingClientRect().height;
  if (h > yer && yer / h >= 0.86) k.style.zoom = yer / h;
});
"""

CSS = """
/* Sayfa telefon ekranı boyutunda (110x235 mm ≈ 416 px): yazılar yakınlaştırmadan okunur. */
@page { size: 110mm 235mm; margin: 0; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; width: 110mm; font-family: 'Segoe UI', Inter, 'Noto Sans', 'DejaVu Sans', Arial, sans-serif, 'Noto Color Emoji'; font-size: 16px; line-height: 1.5; color: #0f172a; background: #fff7ed; }
h2, h3, p { margin: 0; }
h3 { line-height: 1.28; break-after: avoid; }
p, li { orphans: 3; widows: 3; }

/* KAPAK (iki sayfa: başlık + seçmeler) */
.cover { height: 235mm; padding: 11mm 7mm 8mm; color: #fff; position: relative; overflow: hidden; display: flex; flex-direction: column;
  background: linear-gradient(155deg, #1e1b4b 0%, #581c87 40%, #be185d 74%, #ea580c 100%); break-after: page; }
.blob { position: absolute; border-radius: 50%; opacity: .5; }
.b1 { width: 80mm; height: 80mm; right: -30mm; top: -28mm; background: radial-gradient(circle, #fbbf24, transparent 65%); }
.b2 { width: 70mm; height: 70mm; left: -30mm; bottom: 30mm; background: radial-gradient(circle, #22d3ee, transparent 65%); }
.b3 { width: 50mm; height: 50mm; right: 0; bottom: -18mm; background: radial-gradient(circle, #a3e635, transparent 65%); }
.cover > :not(.blob) { position: relative; }
.logo { font-size: 14px; letter-spacing: .22em; font-weight: 800; color: #fde68a; }
.cover h1 { font-size: 58px; line-height: 1; margin: 5mm 0 3mm; font-weight: 900; letter-spacing: -.03em; }
.cover h1 span { color: #fdba74; }
.date { font-size: 16px; color: #fde2f3; }
.stats { display: flex; gap: 8px; margin: 6mm 0; }
.stat { flex: 1; border-radius: 14px; padding: 10px 11px; font-size: 14px; line-height: 1.25; font-weight: 700; }
.stat b { display: block; font-size: 31px; line-height: 1.1; }
.s1 { background: #c2410c; } .s2 { background: #047857; } .s3 { background: #be123c; }
.quote { background: #ffffff1f; border: 1px solid #ffffff40; border-radius: 18px; padding: 16px 18px; }
.quote p { font-size: 20px; font-style: italic; line-height: 1.4; margin-bottom: 8px; }
.quote span { font-size: 15px; color: #fde68a; font-weight: 700; }
.chips { margin-top: auto; display: flex; flex-wrap: wrap; gap: 7px; }
.chip { font-size: 13.5px; font-weight: 700; padding: 5px 11px; border-radius: 999px; }
.chip b { background: #ffffff33; padding: 0 7px; border-radius: 999px; margin-left: 3px; }
.cover h2 { font-size: 21px; line-height: 1.25; color: #fde68a; margin-bottom: 3mm; }
.hello { font-size: 16px; line-height: 1.4; margin-bottom: 4mm; }
.top3 { display: flex; flex-direction: column; gap: 3mm; }
.t { display: flex; gap: 11px; background: #fff; color: #0f172a; border-radius: 16px; padding: 10px; border-left: 7px solid var(--c1); }
.t .vis { width: 24mm; height: 24mm; flex: none; border-radius: 11px; }
.tcat { font-size: 13px; font-weight: 800; color: var(--c1); line-height: 1.3; }
.t h3 { margin: 2px 0 4px; font-size: 17px; }
.t h3, .why { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.why { font-size: 14.5px; color: #475569; line-height: 1.35; margin-bottom: 4px; }

/* KÖŞE, TAKVİM, PAZAR */
.corner { padding: 8mm 6mm; break-after: page; -webkit-box-decoration-break: clone; box-decoration-break: clone; }
.ctitle { display: flex; gap: 13px; align-items: center; margin-bottom: 6mm; }
.ctitle > span { font-size: 34px; flex: none; background: linear-gradient(135deg, #f59e0b, #ec4899); width: 60px; height: 60px; border-radius: 18px; display: grid; place-items: center; }
.ctitle h2 { font-size: 28px; line-height: 1.15; font-weight: 900; color: #831843; }
.ctitle p { color: #9d174d; font-size: 15px; line-height: 1.35; margin-top: 3px; }
.tag { display: inline-block; font-size: 13px; font-weight: 800; letter-spacing: .04em; padding: 4px 11px; border-radius: 999px; color: #fff; margin-bottom: 9px; }
.kutu { background: #fff; border-radius: 18px; padding: 15px 16px; margin-bottom: 5mm; border-top: 7px solid var(--k); box-shadow: 0 3px 12px #0f172a14; break-inside: avoid; }
.kutu .tag { background: var(--k); }
.kutu h3 { font-size: 21px; margin-bottom: 7px; color: var(--k); }
.kutu p { font-size: 16.5px; color: #1e293b; } .kutu p + p { margin-top: 6px; }
.ornek { background: #ede9fe; border-radius: 14px; padding: 11px 13px; margin-top: 11px; font-size: 16px; color: #3b0764; }
.ornek b { display: block; margin-bottom: 3px; color: #6d28d9; }
.felsefe { background: linear-gradient(135deg, #1e1b4b, #4c1d95); border-top: 0; }
.felsefe .tag { background: #fde68a; color: #4c1d95; }
.felsefe h3 { color: #fff; font-family: Georgia, serif; font-size: 23px; } .felsefe p { color: #ede9fe; }
.hayata { background: #ffffff1a; border-radius: 12px; padding: 10px 12px; margin-top: 11px; font-size: 16px; color: #ede9fe; }
.hayata b { color: #fde68a; }
.gun { background: #fff; border-radius: 16px; overflow: hidden; margin-bottom: 4mm; box-shadow: 0 3px 12px #0f172a14; break-inside: avoid; }
.gt { display: flex; align-items: center; gap: 8px; background: linear-gradient(100deg, #4338ca, #7c3aed); color: #fff; padding: 7px 14px; font-size: 17px; font-weight: 700; }
.gun.acil .gt { background: linear-gradient(100deg, #dc2626, #c2410c); }
.gt b { font-size: 26px; line-height: 1.1; } .gt small { font-size: 15px; font-weight: 500; }
.gt em { margin-left: auto; font-style: normal; font-size: 13px; font-weight: 800; background: #ffffff33; padding: 3px 10px; border-radius: 99px; }
.go { padding: 5px 14px; }
.olay { display: flex; gap: 10px; padding: 9px 0; } .olay + .olay { border-top: 1px solid #e2e8f0; }
.olay > span { font-size: 19px; line-height: 1.3; }
.olay p { flex: 1; font-size: 16px; line-height: 1.38; font-weight: 600; color: #1e293b; }
.olay i { display: inline-block; font-style: normal; font-size: 12px; font-weight: 800; color: #fff; padding: 1px 8px; border-radius: 99px; white-space: nowrap; margin-left: 6px; }
.hf { display: flex; gap: 11px; background: #fff; border-radius: 15px; padding: 12px 14px; margin-bottom: 3.5mm; border-left: 7px solid var(--c1); box-shadow: 0 3px 12px #0f172a12; break-inside: avoid; }
.hf > b { font-size: 27px; line-height: 1.1; font-weight: 900; color: var(--c1); min-width: 27px; text-align: center; }
.hf h3 { font-size: 17.5px; margin-bottom: 4px; } .hf p { font-size: 15.5px; line-height: 1.42; color: #334155; }
.soru { background: #fff; border-radius: 15px; padding: 13px 15px; margin-bottom: 4mm; box-shadow: 0 3px 12px #0f172a12; break-inside: avoid; }
.soru h3 { font-size: 17.5px; margin-bottom: 9px; color: #4c1d95; }
.sik span { display: flex; gap: 9px; font-size: 16px; line-height: 1.38; color: #1e293b; margin-top: 7px; }
.sik b { flex: none; width: 24px; height: 24px; line-height: 24px; text-align: center; border-radius: 7px; background: #ede9fe; color: #6d28d9; font-size: 14px; }
.cevap { break-before: page; }
.cevap p { background: #fff; border-radius: 13px; padding: 11px 14px; margin-bottom: 3mm; font-size: 16px; line-height: 1.42; color: #1e293b; break-inside: avoid; }
.cevap p b { color: #6d28d9; }

.kk { background: #fff; border-radius: 14px; padding: 11px 13px; margin-bottom: 3mm; border-left: 6px solid var(--c1); break-inside: avoid; }
.kk h3 { font-size: 17px; margin: 3px 0 4px; } .kk p { font-size: 15.5px; line-height: 1.42; color: #334155; }
.kk .src { margin-top: 5px; }

.kel { background: #fff; border-radius: 16px; padding: 13px 15px; margin-bottom: 4mm; border-left: 7px solid #0369a1; box-shadow: 0 3px 12px #0f172a12; break-inside: avoid; }
.kb { display: flex; align-items: baseline; gap: 10px; } .kb h3 { font-size: 25px; color: #075985; } .kb i { font-size: 14px; color: #64748b; }
.ok { font-size: 15px; color: #475569; } .an { font-size: 18px; font-weight: 800; margin: 3px 0 7px; }
.en { font-size: 16.5px; font-weight: 600; color: #1e293b; } .tr { font-size: 15.5px; color: #475569; }
.ip { background: #e0f2fe; color: #0c4a6e; border-radius: 11px; padding: 8px 11px; margin-top: 8px; font-size: 15px; line-height: 1.4; }
.soru .en { font-weight: 500; font-style: italic; } .cevap > h2 { font-size: 23px; margin-bottom: 4mm; color: #4c1d95; }

/* HABERLER */
.page { padding: 7mm 5mm; -webkit-box-decoration-break: clone; box-decoration-break: clone; }
.sec { margin-bottom: 7mm; }
.band { display: flex; align-items: center; gap: 11px; padding: 10px 13px; border-radius: 16px; color: #fff; margin-bottom: 4mm; break-after: avoid; break-inside: avoid;
  background: linear-gradient(110deg, var(--c1) 45%, var(--c2)); }
.band .em { font-size: 25px; flex: none; background: #ffffff33; width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; }
.band h2 { font-size: 22px; line-height: 1.2; font-weight: 900; }
.band .n { margin-left: auto; font-size: 15px; font-weight: 800; background: #0f172a66; padding: 3px 11px; border-radius: 999px; }
.card { background: #fff; border-radius: 16px; overflow: hidden; margin-bottom: 5mm; border: 1px solid #cbd5e1; break-inside: avoid; -webkit-box-decoration-break: clone; box-decoration-break: clone; }
.vis { position: relative; height: 34mm; overflow: hidden; background: #e2e8f0; break-inside: avoid; break-after: avoid; }
.vis img, .vis .ph { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.ph { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; }
.ph span { font-size: 40px; line-height: 1.2; }
.ph b { color: #fff; font-size: 16px; text-align: center; padding: 0 8px; }
.small .ph span { font-size: 34px; } .small .ph b { display: none; }
.bas { break-inside: avoid; }
.body { padding: 12px 14px 13px; }
.meta { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; font-size: 13px; font-weight: 800; }
.kind { background: var(--c1); color: #fff; padding: 2px 10px; border-radius: 999px; }
.score { margin-left: auto; background: #f1f5f9; color: #334155; padding: 2px 10px; border-radius: 999px; }
.score.hot { background: #dc2626; color: #fff; }
.dl { display: inline-block; background: #fef3c7; color: #92400e; padding: 2px 10px; border-radius: 999px; font-size: 13px; font-weight: 800; }
.dl.urgent { background: #fee2e2; color: #b91c1c; }
.card h3 { font-size: 20px; margin: 9px 0 6px; }
.sum { font-size: 16.5px; line-height: 1.48; color: #1e293b; }
.card ul { margin: 9px 0 0; padding-left: 19px; font-size: 16px; line-height: 1.42; color: #334155; }
.card li { margin-top: 5px; break-inside: avoid; } .card li::marker { color: var(--c1); }
.learn { background: #fef3c7; border-radius: 12px; padding: 10px 12px; margin-top: 11px; font-size: 15.5px; line-height: 1.45; color: #713f12; break-inside: avoid; }
.learn b { display: block; color: #92400e; }
.src { margin-top: 10px; font-size: 14px; line-height: 1.35; color: #64748b; break-before: avoid; }
.src a { color: var(--c1); font-weight: 700; }
.disc { font-size: 13px; line-height: 1.4; color: #64748b; text-align: center; }
"""
