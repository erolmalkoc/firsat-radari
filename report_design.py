"""PDF bülten tasarımı (renkli, görselli, öğretici). report.py bunu kullanır."""
import html
from datetime import datetime

import agents as A

# Canlı kategori renkleri: (ana renk, ikinci renk) → şerit degradesi
PALETTE = {
    "ucus": ("#0284c7", "#22d3ee"), "banka": ("#059669", "#a3e635"), "kazan": ("#b45309", "#fbbf24"),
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


def card(c, shrink, hero=False):
    ag = agent_of(c)
    c1, c2 = PALETTE.get(ag["id"], ("#475569", "#94a3b8"))
    details = "".join(f"<li>{e(d)}</li>" for d in (c.get("details") or [])[:4])
    learn = (f'<div class="learn"><b>💡 Öğren</b>{e(c["learn"])}</div>' if c.get("learn") else "")
    src = ", ".join(dict.fromkeys(s["source"] for s in c.get("sources", [])))[:80]
    link = c["sources"][0]["link"] if c.get("sources") else ""
    return f"""<div class="card {'hero' if hero else ''}" style="--c1:{c1};--c2:{c2}">
  {visual(c, shrink, 'hero' if hero else '')}
  <div class="body">
    <div class="meta"><span class="kind">{KIND.get(c.get('kind'), 'HABER')}</span>{dl_chip(c)}
      <span class="score {'hot' if c['score'] >= 8 else ''}">{'🔥 ' if c['score'] >= 9 else ''}{c['score']}/10</span></div>
    <h3>{e(c['title'])}</h3>
    <p class="sum">{e(c['summary'])}</p>
    <ul>{details}</ul>
    {learn}
    <div class="src">Kaynak: <a href="{e(link)}">{e(src)}</a></div>
  </div>
</div>"""


def corner_page(corner):
    if not corner:
        return ""
    b, t, k = corner["bilgi"], corner["terim"], corner["taktik"]
    extra_top = extra_bottom = ""
    if corner.get("felsefe"):
        f = corner["felsefe"]
        extra_top = (f'<div class="felsefe"><div class="tag">🏛 GÜNÜN FİKRİ · {e(f["dusunur"])}</div>'
                     f'<h3>{e(f["fikir"])}</h3><p>{e(f["aciklama"])}</p>'
                     f'<div class="hayata"><b>Hayata geçir:</b> {e(f.get("hayata"))}</div></div>')
    boxes = []
    if corner.get("merak"):
        m = corner["merak"]
        boxes.append(f'<div class="merak"><div class="tag">🔭 BİLİM MERAKI</div><h3>{e(m["baslik"])}</h3><p>{e(m["metin"])}</p></div>')
    if corner.get("tarihte"):
        h = corner["tarihte"]
        boxes.append(f'<div class="tarih"><div class="tag">📜 TARİHTE BUGÜN</div><h3>{e(h["yil"])}</h3>'
                     f'<p><b>{e(h["olay"])}</b></p><p>{e(h.get("neden"))}</p></div>')
    if boxes:
        extra_bottom = f'<div class="twin" style="margin-top:5mm">{"".join(boxes)}</div>'
    return f"""<section class="corner">
  <div class="ctitle"><span>🎓</span><div><h2>Günün Köşesi</h2><p>Her gün yeni bir fikir, bir merak, bir bilgi</p></div></div>
  {extra_top}
  <div class="bilgi">
    <div class="tag">📚 BUNU BİLİYOR MUYDUN?</div>
    <h3>{e(b['baslik'])}</h3>
    <p>{e(b['metin'])}</p>
    <div class="ornek"><b>🧮 Örnek hesap</b>{e(b.get('ornek'))}</div>
  </div>
  <div class="twin">
    <div class="terim"><div class="tag">🔤 GÜNÜN TERİMİ</div><h3>{e(t['kelime'])}</h3><p>{e(t['anlam'])}</p></div>
    <div class="taktik"><div class="tag">💰 PARA TAKTİĞİ</div><h3>{e(k['baslik'])}</h3><p>{e(k['metin'])}</p></div>
  </div>
  {extra_bottom}
</section>"""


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
            satir += (f'<div class="olay"><span>{ad.get(o["agent"], {}).get("emoji", "•")}</span><p>{e(o["olay"])}</p>'
                      + (f'<i style="background:{renk}">{t}</i>' if t else "") + "</div>")
        html += (f'<div class="gun{" acil" if n <= 1 else ""}"><div class="gt"><b>{d.day}</b>{AYLAR[d.month - 1]}'
                 f'<small>{GUNLER[d.weekday()]}</small><em>{ne}</em></div><div class="go">{satir}</div></div>')
    return f"""<section class="corner ek">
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
    out = f"""<section class="corner ek hafta">
  <div class="ctitle"><span>🗓️</span><div><h2>Haftanın Özeti</h2><p>Bu haftanın en önemli {len(p["ozet"])} gelişmesi</p></div></div>
  {ozet}
</section>"""
    if p.get("test"):
        soru = "".join(
            f'<div class="soru"><h3>{i}. {e(t["soru"])}</h3><div class="sik">'
            + "".join(f'<span><b>{"ABCD"[j]}</b>{e(s)}</span>' for j, s in enumerate(t["siklar"])) + "</div></div>"
            for i, t in enumerate(p["test"], 1))
        cevap = "".join(f'<p><b>{i}-{"ABCD"[t["dogru"]]}</b> {e(t["aciklama"])}</p>' for i, t in enumerate(p["test"], 1))
        out += f"""<section class="corner ek">
  <div class="ctitle"><span>🧠</span><div><h2>Mini Test</h2><p>Bu hafta ne öğrendin? Cevaplar en altta, ters yazılı</p></div></div>
  {soru}<div class="cevap">{cevap}</div>
</section>"""
    return out


def build(cards, title_time, corner, shrink, for_you=None, takvim=None, pazar=None):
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
        quote = (f'<div class="quote"><div class="qm">“</div><p>{e(corner["soz"]["metin"])}</p>'
                 f'<span>— {e(corner["soz"]["sahibi"])}</span></div>')
    items = picks or [(c, "") for c in top]
    top_html = "".join(f"""<div class="t" style="--c1:{PALETTE.get(c['agent'], ('#475569',))[0]}">
        {visual(c, shrink, 'small')}<div><div class="tcat">{agent_of(c)['emoji']} {e(agent_of(c)['name'])}</div>
        <h3>{e(c['title'])}</h3>{f'<div class="why">💬 {e(why)}</div>' if why else ''}{dl_chip(c)}</div></div>""" for c, why in items)
    head = (f"👋 {e(for_you['name'].upper())}, BUGÜN İLGİNİ ÇEKEBİLİR" if picks else "🔥 BU TURUN EN ÖNEMLİLERİ")
    hello = f'<div class="hello">{e(for_you.get("selam"))}</div>' if picks and for_you.get("selam") else ""

    chips = "".join(
        f'<span class="chip" style="background:{PALETTE[a["id"]][0]}">{a["emoji"]} {e(a["name"])} '
        f'<b>{sum(1 for c in live if c["agent"] == a["id"])}</b></span>'
        for a in A.AGENTS if a["id"] in PALETTE and any(c["agent"] == a["id"] for c in live))

    secs = []
    for ag in A.AGENTS:
        cs = [c for c in live if c["agent"] == ag["id"] and c["score"] >= 5][:5]
        if not cs:
            continue
        c1, c2 = PALETTE.get(ag["id"], ("#475569", "#94a3b8"))
        hero = len(cs) % 2 == 1
        body = card(cs[0], shrink, hero=hero) + "".join(card(c, shrink) for c in cs[1:])
        secs.append(f"""<section class="sec" style="--c1:{c1};--c2:{c2}">
          <div class="band"><span class="em">{ag['emoji']}</span><h2>{e(ag['name'])}</h2>
          <span class="n">{len(cs)} öne çıkan</span></div><div class="grid">{body}</div></section>""")

    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="cover">
  <div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>
  <div class="logo">📡 FIRSAT RADARI</div>
  <h1>Kaçırma<br><span>Bülteni</span></h1>
  <div class="date">{e(date_str)}</div>
  <div class="stats">
    <div class="stat s1"><b>{len(live)}</b>yeni başlık</div>
    <div class="stat s2"><b>{firsat_n}</b>fırsat</div>
    <div class="stat s3"><b>{urgent_n}</b>3 gün içinde bitiyor</div>
  </div>
  {quote}
  <h2>{head}</h2>{hello}
  <div class="top3">{top_html}</div>
  <div class="chips">{chips}</div>
</div>
{corner_page(corner)}
{pazar_page(pazar)}{takvim_page(takvim)}
<div class="page">{''.join(secs)}
<div class="disc">Fırsat Radarı · {e(date_str)} · Haber/forum/sosyal medya kaynaklarından yapay zekâ ile özetlenir. Yatırım tavsiyesi değildir.</div></div>
</body></html>"""


CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: 'Segoe UI', Inter, 'Noto Sans', 'DejaVu Sans', Arial, sans-serif, 'Noto Color Emoji'; color: #0f172a; background: #fff7ed; }

/* KAPAK */
.cover { height: 297mm; padding: 20mm 18mm 14mm; color: #fff; position: relative; overflow: hidden;
  background: linear-gradient(150deg, #1e1b4b 0%, #581c87 40%, #be185d 72%, #ea580c 100%); page-break-after: always; }
.blob { position: absolute; border-radius: 50%; filter: blur(2px); opacity: .55; }
.b1 { width: 120mm; height: 120mm; right: -40mm; top: -40mm; background: radial-gradient(circle, #fbbf24, transparent 65%); }
.b2 { width: 90mm; height: 90mm; left: -30mm; bottom: 40mm; background: radial-gradient(circle, #22d3ee, transparent 65%); }
.b3 { width: 70mm; height: 70mm; right: 10mm; bottom: -20mm; background: radial-gradient(circle, #a3e635, transparent 65%); }
.cover > :not(.blob):not(.chips) { position: relative; }
.logo { font-size: 13px; letter-spacing: .3em; font-weight: 800; color: #fde68a; }
.cover h1 { font-size: 60px; line-height: .98; margin: 6mm 0 3mm; font-weight: 900; letter-spacing: -.03em; }
.cover h1 span { color: #fdba74; }
.date { font-size: 16px; color: #fde2f3; }
.stats { display: flex; gap: 8px; margin: 7mm 0 6mm; }
.stat { border-radius: 14px; padding: 9px 14px; font-size: 12px; font-weight: 600; color: #fff; box-shadow: 0 4px 14px #0003; }
.stat b { display: block; font-size: 26px; line-height: 1.05; }
.s1 { background: linear-gradient(135deg, #f97316, #facc15); } .s2 { background: linear-gradient(135deg, #10b981, #22d3ee); }
.s3 { background: linear-gradient(135deg, #ef4444, #f472b6); }
.quote { background: #ffffff1f; border: 1px solid #ffffff40; border-radius: 18px; padding: 10px 16px 12px 52px; margin-bottom: 6mm; position: relative; }
.quote .qm { position: absolute; left: 12px; top: -8px; font-size: 64px; color: #fde68a; font-family: Georgia, serif; }
.quote p { margin: 0 0 4px; font-size: 15.5px; font-style: italic; line-height: 1.4; }
.quote span { font-size: 12px; color: #fde68a; font-weight: 700; }
.cover h2 { font-size: 13px; letter-spacing: .16em; color: #fde68a; margin: 0 0 3mm; }
.top3 { display: flex; flex-direction: column; gap: 3.2mm; }
.t { display: flex; gap: 11px; align-items: center; background: #ffffffee; color: #0f172a; border-radius: 14px; padding: 7px; border-left: 6px solid var(--c1); }
.t .vis { width: 42mm; height: 23mm; flex: none; border-radius: 10px; }
.tcat { font-size: 10px; font-weight: 800; color: var(--c1); text-transform: uppercase; letter-spacing: .05em; }
.t h3 { margin: 2px 0 3px; font-size: 14.5px; line-height: 1.25; }
.chips { position: absolute; left: 18mm; right: 18mm; bottom: 12mm; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: 11px; font-weight: 700; padding: 5px 10px; border-radius: 999px; color: #fff; box-shadow: 0 2px 8px #0003; }
.chip b { background: #ffffff33; padding: 0 6px; border-radius: 999px; margin-left: 3px; }

/* GÜNÜN KÖŞESİ */
.corner { min-height: 297mm; padding: 14mm 15mm; page-break-after: always;
  background: linear-gradient(180deg, #fef3c7, #fce7f3 55%, #e0e7ff); }
.ctitle { display: flex; gap: 12px; align-items: center; margin-bottom: 7mm; }
.ctitle > span { font-size: 40px; background: linear-gradient(135deg, #f59e0b, #ec4899); width: 62px; height: 62px; border-radius: 18px; display: grid; place-items: center; box-shadow: 0 6px 18px #ec489955; }
.ctitle h2 { margin: 0; font-size: 30px; font-weight: 900; color: #831843; }
.ctitle p { margin: 0; color: #9d174d; font-size: 13px; }
.tag { display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: .08em; padding: 4px 10px; border-radius: 999px; color: #fff; margin-bottom: 8px; }
.bilgi { background: #fff; border-radius: 20px; padding: 16px 18px; box-shadow: 0 8px 24px #7c3aed22; border-top: 7px solid #7c3aed; margin-bottom: 6mm; }
.bilgi .tag { background: linear-gradient(90deg, #7c3aed, #ec4899); }
.bilgi h3 { margin: 0 0 8px; font-size: 21px; color: #4c1d95; }
.bilgi p { margin: 0 0 10px; font-size: 13px; line-height: 1.6; color: #334155; }
.ornek { background: linear-gradient(135deg, #ede9fe, #fce7f3); border-radius: 14px; padding: 11px 14px; font-size: 12.5px; line-height: 1.55; color: #3b0764; }
.ornek b { display: block; margin-bottom: 4px; color: #6d28d9; }
.twin { display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }
.terim, .taktik { background: #fff; border-radius: 20px; padding: 14px 16px; box-shadow: 0 8px 24px #0f172a14; }
.terim { border-top: 7px solid #0891b2; } .terim .tag { background: linear-gradient(90deg, #0891b2, #22d3ee); }
.taktik { border-top: 7px solid #16a34a; } .taktik .tag { background: linear-gradient(90deg, #16a34a, #a3e635); }
.terim h3, .taktik h3 { margin: 0 0 6px; font-size: 17px; }
.terim h3 { color: #155e75; } .taktik h3 { color: #14532d; }
.terim p, .taktik p { margin: 0; font-size: 12.5px; line-height: 1.55; color: #334155; }
.felsefe { background: linear-gradient(135deg, #1e1b4b, #4c1d95); color: #ede9fe; border-radius: 20px; padding: 16px 18px; margin-bottom: 6mm; box-shadow: 0 8px 24px #4c1d9544; }
.felsefe .tag { background: #fde68a; color: #4c1d95; }
.felsefe h3 { margin: 0 0 7px; font-size: 20px; color: #fff; font-family: Georgia, serif; }
.felsefe p { margin: 0 0 8px; font-size: 13px; line-height: 1.6; }
.hayata { background: #ffffff1a; border-radius: 12px; padding: 8px 12px; font-size: 12.5px; }
.hayata b { color: #fde68a; }
.merak, .tarih { background: #fff; border-radius: 20px; padding: 14px 16px; box-shadow: 0 8px 24px #0f172a14; }
.merak { border-top: 7px solid #4338ca; } .merak .tag { background: linear-gradient(90deg, #4338ca, #a78bfa); }
.tarih { border-top: 7px solid #b45309; } .tarih .tag { background: linear-gradient(90deg, #b45309, #f59e0b); }
.merak h3, .tarih h3 { margin: 0 0 6px; font-size: 17px; } .merak h3 { color: #312e81; } .tarih h3 { color: #78350f; }
.merak p, .tarih p { margin: 0 0 5px; font-size: 12.5px; line-height: 1.55; color: #334155; }
.why { font-size: 11.5px; color: #475569; line-height: 1.35; margin-top: 2px; }
.hello { font-size: 13px; color: #fff; margin: -1mm 0 3mm; line-height: 1.45; opacity: .95; }

/* TAKVİM + PAZAR */
.corner { padding-top: 11mm; padding-bottom: 8mm; } .corner > * { zoom: .87; }
.corner.hafta > * { zoom: 1; }
.gun { display: flex; background: #fff; border-radius: 18px; overflow: hidden; margin-bottom: 4mm; box-shadow: 0 6px 18px #0f172a14; break-inside: avoid; }
.gt { width: 34mm; flex: none; background: linear-gradient(160deg, #4338ca, #7c3aed); color: #fff; padding: 10px 8px; text-align: center; font-size: 13px; font-weight: 700; }
.gun.acil .gt { background: linear-gradient(160deg, #dc2626, #ea580c); }
.gt b { display: block; font-size: 32px; line-height: 1; } .gt small { display: block; font-weight: 500; opacity: .9; }
.gt em { display: inline-block; margin-top: 5px; font-style: normal; font-size: 9.5px; font-weight: 800; background: #ffffff33; padding: 2px 8px; border-radius: 99px; }
.go { flex: 1; padding: 7px 14px; display: flex; flex-direction: column; justify-content: center; }
.olay { display: flex; align-items: center; gap: 9px; padding: 4px 0; } .olay + .olay { border-top: 1px solid #f1f5f9; }
.olay p { margin: 0; flex: 1; font-size: 13px; font-weight: 600; color: #1e293b; }
.olay i { font-style: normal; font-size: 9px; font-weight: 800; color: #fff; padding: 2px 7px; border-radius: 99px; white-space: nowrap; }
.hf { display: flex; gap: 12px; align-items: center; background: #fff; border-radius: 15px; padding: 9px 14px; margin-bottom: 3mm; border-left: 7px solid var(--c1); box-shadow: 0 5px 14px #0f172a12; break-inside: avoid; }
.hf > b { font-size: 25px; font-weight: 900; color: var(--c1); width: 32px; text-align: center; }
.hf h3 { margin: 0 0 2px; font-size: 14.5px; color: #0f172a; } .hf p { margin: 0; font-size: 12px; line-height: 1.4; color: #475569; }
.soru { background: #fff; border-radius: 15px; padding: 10px 15px; margin-bottom: 3.5mm; box-shadow: 0 5px 14px #0f172a12; break-inside: avoid; }
.soru h3 { margin: 0 0 7px; font-size: 14px; color: #4c1d95; }
.sik { display: grid; grid-template-columns: 1fr 1fr; gap: 5px 10px; } .sik span { font-size: 12px; line-height: 1.35; color: #334155; }
.sik b { display: inline-block; width: 18px; height: 18px; line-height: 18px; text-align: center; border-radius: 6px; background: #ede9fe; color: #6d28d9; margin-right: 6px; font-size: 11px; }
.cevap { transform: rotate(180deg); margin-top: 5mm; padding: 9px 14px; border: 1px dashed #a78bfa; border-radius: 12px; break-inside: avoid; }
.cevap p { margin: 2px 0; font-size: 10px; line-height: 1.35; color: #475569; }

/* BÖLÜMLER */
.page { padding: 10mm 12mm 10mm; }
.sec { margin-bottom: 8mm; }
.band { display: flex; align-items: center; gap: 10px; padding: 10px 16px; border-radius: 16px; color: #fff; margin-bottom: 5mm; break-after: avoid;
  background: linear-gradient(110deg, var(--c1), var(--c2)); box-shadow: 0 6px 18px color-mix(in srgb, var(--c1) 35%, transparent); }
.band .em { font-size: 28px; background: #ffffff33; width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; }
.band h2 { margin: 0; font-size: 22px; font-weight: 900; letter-spacing: -.01em; }
.band .n { margin-left: auto; font-size: 11.5px; font-weight: 700; background: #ffffff33; padding: 4px 10px; border-radius: 999px; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }
.card { background: #fff; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 14px #0f172a14; break-inside: avoid; display: flex; flex-direction: column; border: 1px solid color-mix(in srgb, var(--c1) 18%, white); }
.card.hero { grid-column: 1 / -1; flex-direction: row; }
.card.hero .vis { width: 44%; height: auto; min-height: 56mm; }
.card.hero .body { width: 56%; }
.vis { position: relative; height: 36mm; overflow: hidden; background: #e2e8f0; }
.vis img, .vis .ph { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.ph { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; }
.ph span { font-size: 36px; filter: drop-shadow(0 2px 6px #0006); }
.ph b { color: #fff; font-size: 13px; letter-spacing: .05em; text-transform: uppercase; text-align: center; padding: 0 8px; }
.small .ph span { font-size: 24px; } .small .ph b { font-size: 9px; }
.body { padding: 9px 12px 11px; }
.meta { display: flex; gap: 5px; align-items: center; flex-wrap: wrap; font-size: 9.5px; font-weight: 800; }
.kind { background: linear-gradient(90deg, var(--c1), var(--c2)); color: #fff; padding: 2px 8px; border-radius: 999px; letter-spacing: .05em; }
.score { margin-left: auto; background: #f1f5f9; color: #334155; padding: 2px 8px; border-radius: 999px; }
.score.hot { background: linear-gradient(90deg, #f97316, #ef4444); color: #fff; }
.dl { background: #fef3c7; color: #b45309; padding: 2px 8px; border-radius: 999px; font-size: 9.5px; font-weight: 800; }
.dl.urgent { background: #fee2e2; color: #b91c1c; }
.card h3 { font-size: 14px; line-height: 1.28; margin: 6px 0 4px; color: #0f172a; }
.card.hero h3 { font-size: 17.5px; }
.sum { font-size: 11px; color: #334155; margin: 0 0 5px; line-height: 1.42; }
.card ul { margin: 0 0 6px; padding-left: 15px; font-size: 10px; color: #475569; line-height: 1.4; }
.card li { margin: 2px 0; } .card li::marker { color: var(--c1); }
.learn { background: linear-gradient(135deg, #fef9c3, #fde68a); border-radius: 10px; padding: 6px 9px; font-size: 10px; line-height: 1.45; color: #713f12; }
.learn b { display: block; color: #a16207; font-size: 10px; margin-bottom: 1px; }
.src { margin-top: 6px; font-size: 8.8px; color: #94a3b8; }
.src a { color: var(--c1); text-decoration: none; font-weight: 600; }
.disc { font-size: 9px; color: #94a3b8; text-align: center; margin-top: 6mm; }
"""
