"""Ham veri kaynakları: Google Haberler, RSS akışları, X (Twitter) trendleri,
Google Trends, Ekşi gündem, DonanımHaber Sıcak Fırsatlar.

Her fonksiyon aynı biçimde liste döner:
  {"title", "link", "source", "date" (ISO veya ""), "desc"}
Hata olursa boş liste döner — bir kaynağın çökmesi ajanı durdurmaz.
"""
import html
import re
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5",
}
TIMEOUT = 20


def _get(url):
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text


def _clean(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _iso(datestr):
    if not datestr:
        return ""
    try:
        return parsedate_to_datetime(datestr).astimezone(timezone.utc).isoformat()
    except Exception:
        return ""


def parse_rss(xml_text, source_name=""):
    out = []
    root = ET.fromstring(xml_text.encode("utf-8"))
    for it in root.iter("item"):
        title = _clean(it.findtext("title"))
        if not title:
            continue
        src_el = it.find("source")
        src = src_el.text if src_el is not None and src_el.text else source_name
        # Google Haberler başlığın sonuna " - Kaynak" ekler
        if src and title.endswith(" - " + src):
            title = title[: -len(" - " + src)]
        img = ""
        for ch in it:  # Bing <News:Image>, <media:content>, <enclosure>
            tag = ch.tag.split("}")[-1].lower()
            if tag == "image" and (ch.text or "").startswith("http"):
                img = ch.text.strip()
                if "bing.com/th" in img:
                    img += "&w=700&h=394&c=14"
            elif tag in ("content", "thumbnail", "enclosure") and ch.get("url", "").startswith("http")                     and ("image" in (ch.get("type") or "image") or ch.get("medium") == "image"):
                img = img or ch.get("url")
        out.append({
            "title": title,
            "link": (it.findtext("link") or "").strip(),
            "source": src,
            "date": _iso(it.findtext("pubDate")),
            "desc": _clean(it.findtext("description"))[:400],
            "image": img,
        })
    return out


def google_news(query, days=2, limit=12):
    q = f"{query} when:{days}d"
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q)
           + "&hl=tr&gl=TR&ceid=TR:tr")
    try:
        items = parse_rss(_get(url))[:limit]
        for i in items:
            i["desc"] = ""  # Google Haberler açıklaması sadece başlığın tekrarı
        return items
    except Exception:
        return []


def bing_news(query, days=3, limit=10):
    """Bing Haberler RSS — doğrudan makale linki + kısa açıklama verir."""
    url = ("https://www.bing.com/news/search?q=" + urllib.parse.quote(query)
           + "&format=rss&setlang=tr-TR&cc=TR")
    try:
        items = parse_rss(_get(url), "Bing")
    except Exception:
        return []
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    out = []
    for i in items:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(i["link"]).query)
        i["link"] = q.get("url", [i["link"]])[0]
        host = urllib.parse.urlparse(i["link"]).netloc.replace("www.", "")
        i["source"] = host or "Bing"
        if i["date"]:
            try:
                if datetime.fromisoformat(i["date"]).timestamp() < cutoff:
                    continue
            except ValueError:
                pass
        out.append(i)
    return out[:limit]


TR = timezone(timedelta(hours=3))
KART_SITE = ("maximumgenc.com.tr", "maximum.com.tr", "isbank.com.tr")
KART_NOT = ("(EDİTÖR NOTU: detayda şunları yaz: nasıl katılınır, en az harcama, en fazla kazanç, son gün, "
            "hangi kartlar dahil ya da hariç; Maximum Genç metinde geçiyorsa mutlaka belirt. Birden çok marka varsa "
            "alt sınır ve kazancı MARKA MARKA yaz, birinin tutarını hepsine yazma.) ")


def _duz(t):
    return _clean(re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", t))


def _kampanya(ad, url, bitis, img="", desc=""):
    """Bağlantıya bitiş ayı eklenir: ay başında yenilenen kampanya yeni sayılır, aynısı tekrar gitmez."""
    son = f"Son gün: {bitis:%d.%m.%Y}. " if bitis else ""
    return {"title": _clean(ad), "link": url + (f"#{bitis:%Y-%m}" if bitis else ""), "date": "", "image": img,
            "source": "Maximum Genç" if "genc" in url else "Maximum" if "maximum" in url else "İş Bankası",
            "desc": son + _clean(desc)}


def maximum_genc():
    """Maximum Genç'in resmi sitesindeki güncel kampanyalar."""
    kok = "https://www.maximumgenc.com.tr"
    try:
        t = _get(kok + "/kampanyalar")
    except Exception:
        return []
    ay = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()

    def bitis(url):
        try:
            m = re.search(r"Geçerli Tarihler .{8,25}? - (\d\d?) (\w+) (20\d\d)", _duz(_get(url)))
            return datetime(int(m[3]), ay.index(m[2]) + 1, int(m[1]))
        except Exception:
            return None
    out = []
    for b in t.split('<div class="item ">')[1:]:
        m = re.search(r'<h3><a href="(/[^"]+)">(.*?)</a></h3>\s*<p>(.*?)</p>', b, re.S)
        if m and "tum-kampanyalar" not in m[1]:
            img = re.search(r'<img src="([^"]+)"', b)
            out.append((m[2], kok + m[1], kok + img[1] if img else "", m[3]))
    with ThreadPoolExecutor(4) as h:
        return [_kampanya(a, u, b, i, d) for (a, u, i, d), b in zip(out, h.map(lambda x: bitis(x[1]), out))]


def maximum_kart():
    """maximum.com.tr'deki geçerli kampanyalar (taksit ve özel kart kampanyaları hariç)."""
    t = ""
    try:  # sayfa 16 MB; geçmiş kampanyalar başlayınca indirmeyi bırak
        with requests.get("https://www.maximum.com.tr/kampanyalar", headers=UA, timeout=45, stream=True) as r:
            r.raise_for_status()
            buf = bytearray()
            for p in r.iter_content(262144):
                buf += p
                if "Geçmiş Kampanya".encode() in buf[-len(p) - 40:]:
                    break
        t = buf.decode("utf-8", "replace").split("Geçmiş Kampanya")[0]
    except Exception:
        return []
    out, gorulen = [], set()
    for b in t.split('itemprop="itemListElement"')[1:]:
        ad = re.search(r'itemprop="name" content="([^"]+)', b)
        url = re.search(r"""itemprop="url" content='([^']+)""", b)
        gun = re.search(r"Son (\d+) Gün", b)
        img = re.search(r"""itemprop="image" content='([^']+)""", b)
        if not (ad and url and gun) or url[1] in gorulen or re.search(
                r"(?i)taksit|pati kart|tema kart|ticari|maximiles|emeklilik", _clean(ad[1])):
            continue
        gorulen.add(url[1])
        bitis = datetime.now(TR) + timedelta(days=int(gun[1]) - 1)  # "Son 1 Gün" = bugün bitiyor
        out.append(_kampanya(ad[1], url[1], bitis, img[1] if img else ""))
    return out


def isbank():
    """isbank.com.tr bireysel kampanyaları (arkadaşını öner, kredi, İşCep)."""
    try:
        t = _get("https://www.isbank.com.tr/kampanyalar")
    except Exception:
        return []
    out = []
    for u, x in re.findall(r'<a\b[^>]*href="(/kampanyalar/[^"]+)"[^>]*>(.*?)</a>', t, re.S):
        m = re.match(r"(.+?) Bitiş Tarihi: (\d\d\.\d\d\.\d{4})(.*)", _clean(x))
        if m and not re.search(r"(?i)taksit|is-black|ticari|etsde", u + m[1]):
            out.append(_kampanya(m[1], "https://www.isbank.com.tr" + u, datetime.strptime(m[2], "%d.%m.%Y"), "", m[3]))
    return out


def kampanya_metni(url):
    """Resmi kampanya sayfasının tarih ve şart bölümü (menüler hariç)."""
    try:
        x = _duz(_get(url.split("#")[0]))
    except Exception:
        return ""
    m = re.search(r"Geçerli Tarihler|KAMPANYA TARİHLERİ|Bitiş Tarihi|Kampanya (?:Koşulları|Şartları|Detay)", x)
    return KART_NOT + x[max(0, m.start() - 200):m.start() + 3800] if m else ""


def article_page(url, max_chars=2500):
    """Makale sayfasından (düz metin, kapak görseli URL'si) döner."""
    if any(k in url for k in KART_SITE) and "#" in url or "maximumgenc.com.tr" in url:
        return kampanya_metni(url), ""
    if not url or "news.google.com" in url:
        return "", ""
    try:
        r = requests.get(url, headers=UA, timeout=15)
        r.raise_for_status()
        if "charset" not in r.headers.get("content-type", "").lower():
            r.encoding = r.apparent_encoding
        t = r.text
    except Exception:
        return "", ""
    img = ""
    m = (re.search(r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)""", t)
         or re.search(r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:image""", t)
         or re.search(r"""<meta[^>]+name=["']twitter:image["'][^>]+content=["']([^"']+)""", t))
    if m:
        img = urllib.parse.urljoin(url, html.unescape(m.group(1).strip()))
        if (not img.startswith("http") or img.lower().endswith((".svg", ".gif"))
                or "logo" in img.lower() or "donanimhaber.com" in url):  # forum: görsel = site logosu
            img = ""
    t = re.sub(r"(?is)<(script|style|nav|footer|header|aside)[^>]*>.*?</\1>", " ", t)
    paras = [_clean(p) for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", t)]
    paras = [p for p in paras if len(p) > 50 and "çerez" not in p.lower()
             and "cookie" not in p.lower()]
    return " ".join(paras)[:max_chars], img


def article_text(url, max_chars=2500):
    return article_page(url, max_chars)[0]


def rss(url, name, limit=20):
    try:
        return parse_rss(_get(url), name)[:limit]
    except Exception:
        return []


def x_trends(limit=30):
    """trends24.in — Türkiye X (Twitter) gündemi, son saat ilk sırada."""
    try:
        t = _get("https://trends24.in/turkey/")
    except Exception:
        return []
    names = re.findall(
        r'<a href="https://(?:twitter|x)\.com/search\?q=[^"]+"[^>]*>([^<]+)</a>', t)
    seen, out = set(), []
    for n in names:
        n = html.unescape(n).strip()
        if n.lower() in seen:
            continue
        seen.add(n.lower())
        out.append({
            "title": n,
            "link": "https://x.com/search?q=" + urllib.parse.quote(n),
            "source": "X Gündem",
            "date": datetime.now(timezone.utc).isoformat(),
            "desc": f"X Türkiye trend sırası: {len(out) + 1}",
        })
        if len(out) >= limit:
            break
    return out


def google_trends(limit=20):
    """Google'da Türkiye'de bugün en çok aranan konular + ilgili haber başlıkları."""
    try:
        t = _get("https://trends.google.com/trending/rss?geo=TR")
        root = ET.fromstring(t.encode("utf-8"))
    except Exception:
        return []
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for it in root.iter("item"):
        title = _clean(it.findtext("title"))
        traffic = it.findtext("ht:approx_traffic", default="", namespaces=ns)
        news = it.findall("ht:news_item", ns)
        heads = [_clean(n.findtext("ht:news_item_title", default="", namespaces=ns))
                 for n in news[:2]]
        link = ""
        if news:
            link = news[0].findtext("ht:news_item_url", default="", namespaces=ns)
        out.append({
            "title": title,
            "link": link or "https://www.google.com/search?q=" + urllib.parse.quote(title),
            "source": "Google Trends",
            "date": _iso(it.findtext("pubDate")),
            "desc": f"Arama: {traffic}. " + " | ".join(h for h in heads if h),
        })
        if len(out) >= limit:
            break
    return out


def eksi_gundem(limit=25):
    try:
        t = _get("https://eksisozluk.com/basliklar/gundem")
    except Exception:
        return []
    out = []
    for href, title, cnt in re.findall(
            r'<a\s+href="(/[^"]+?)\?a=popular">([^<]+)<small>(\d+)</small>', t):
        out.append({
            "title": html.unescape(title).strip(),
            "link": "https://eksisozluk.com" + href,
            "source": "Ekşi Sözlük",
            "date": datetime.now(timezone.utc).isoformat(),
            "desc": f"{cnt} entry (bugün)",
        })
        if len(out) >= limit:
            break
    return out


DH_GENEL = ["https://forum.donanimhaber.com/",
            "https://forum.donanimhaber.com/sicak-firsatlar--f193",
            "https://forum.donanimhaber.com/banka-kredi-karti-firsatlari--f2119"]


def donanimhaber_firsatlar(limit=30):
    """DonanımHaber Sıcak Fırsatlar — kullanıcıların paylaştığı gerçek indirimler.
    Başlıklar link slug'ından okunur (sayfa yapısı değişse de çalışır)."""
    out, seen = [], set()
    for page in DH_GENEL:
        try:
            t = _get(page)
        except Exception:
            continue
        for slug, tid in re.findall(r'href="(?:https://forum\.donanimhaber\.com)?/([a-z0-9-]{20,})--(1\d{8})"', t):
            if tid in seen or "ana-konu" in slug:
                continue
            seen.add(tid)
            out.append({
                "title": slug.replace("-", " "),
                "link": f"https://forum.donanimhaber.com/{slug}--{tid}",
                "source": "DonanımHaber Sıcak Fırsatlar",
                "date": "",
                "desc": "",
            })
    # büyük konu numarası = daha yeni konu
    out.sort(key=lambda x: x["link"].rsplit("--", 1)[-1], reverse=True)
    return out[:limit]


def donanimhaber_giyim(days=5, limit=15):
    """DonanımHaber gıda/giyim/aksesuar fırsatları. Listedeki tarih SON MESAJA ait olduğu için
    konunun gerçek açılış tarihi konu sayfasından okunur; eski konular alınmaz."""
    try:
        t = _get("https://forum.donanimhaber.com/gida-giyim-ve-aksesuar--f601")
    except Exception:
        return []
    topics = {}
    for slug, tid in re.findall(r'href="/([a-z0-9-]{12,})--(1\d{8})"', t):
        topics.setdefault(tid, slug)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    out = []
    for tid in sorted(topics, reverse=True)[:limit]:  # büyük numara = yeni konu
        link = f"https://forum.donanimhaber.com/{topics[tid]}--{tid}"
        try:
            page = _get(link)
            opened = min(datetime.fromisoformat(re.sub(r"\.\d+", "", d))
                         for d in re.findall(r'"datePublished":"([^"]+)"', page))
        except Exception:  # tarihi okunamayan konu güvenilmez → atla
            continue
        if opened < cutoff:
            continue
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        out.append({
            "title": html.unescape(m.group(1)).strip() if m else topics[tid].replace("-", " "),
            "link": link, "source": "DonanımHaber Giyim Fırsatları",
            "date": opened.astimezone(timezone.utc).isoformat(), "desc": "",
        })
    return out


FEEDS = {
    "aa_ekonomi": ("https://www.aa.com.tr/tr/rss/default?cat=ekonomi", "Anadolu Ajansı"),
    "bloomberght": ("https://www.bloomberght.com/rss", "Bloomberg HT"),
    "dunya": ("https://www.dunya.com/rss", "Dünya"),
    "haberturk_ekonomi": ("https://www.haberturk.com/rss/ekonomi.xml", "Habertürk"),
    "bbc_turkce": ("https://feeds.bbci.co.uk/turkce/rss.xml", "BBC Türkçe"),
    # siber güvenlik
    "thehackernews": ("https://feeds.feedburner.com/TheHackersNews", "The Hacker News"),
    "bleeping": ("https://www.bleepingcomputer.com/feed/", "BleepingComputer"),
    "krebs": ("https://krebsonsecurity.com/feed/", "Krebs on Security"),
    # yazılım & teknoloji
    "techcrunch": ("https://techcrunch.com/feed/", "TechCrunch"),
    "arstechnica": ("https://feeds.arstechnica.com/arstechnica/index", "Ars Technica"),
    "webtekno": ("https://www.webtekno.com/rss.xml", "Webtekno"),
    "shiftdelete": ("https://shiftdelete.net/feed", "ShiftDelete"),
    "donanimhaber_rss": ("https://www.donanimhaber.com/rss/tum/", "DonanımHaber"),
    # bilim & uzay
    "nasa": ("https://www.nasa.gov/news-release/feed/", "NASA"),
    "spacecom": ("https://www.space.com/feeds/all", "Space.com"),
    "sciencedaily": ("https://www.sciencedaily.com/rss/top/science.xml", "ScienceDaily"),
    "physorg": ("https://phys.org/rss-feed/breaking/", "Phys.org"),
    "quanta": ("https://api.quantamagazine.org/feed/", "Quanta Magazine"),
    "evrimagaci": ("https://evrimagaci.org/rss.xml", "Evrim Ağacı"),
    "aa_bilim": ("https://www.aa.com.tr/tr/rss/default?cat=bilim-teknoloji", "Anadolu Ajansı"),
}
