"""Görselli PDF bülten: kartlardan HTML üretir, Microsoft Edge (headless) ile PDF'e basar."""
import html
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

import agents as A
import sources as S

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "reports"
OUT.mkdir(parents=True, exist_ok=True)

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

COLORS = {"ucus": "#0ea5e9", "banka": "#16a34a", "alisveris": "#f97316", "ekonomi": "#6366f1",
          "borsa": "#059669", "dunya": "#dc2626", "gundem": "#db2777"}
KIND = {"firsat": "FIRSAT", "karar": "KARAR", "gelisme": "GELİŞME", "gundem": "GÜNDEM"}
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül",
         "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

e = lambda s: html.escape(str(s or ""))


def days_left(dl):
    if not dl:
        return None
    try:
        d = datetime.strptime(dl, "%Y-%m-%d").date()
    except ValueError:
        return None
    return (d - datetime.now(A.TR).date()).days


def dl_chip(c):
    n = days_left(c.get("deadline"))
    if n is None or n < 0:
        return ""
    txt = "BUGÜN SON GÜN" if n == 0 else "YARIN SON GÜN" if n == 1 else f"{n} GÜN KALDI"
    return f'<span class="dl {"urgent" if n <= 2 else ""}">⏳ {txt}</span>'


_img_cache = {}


def shrink(url, w=760, h=460):
    """Görseli indirip küçültür, JPEG data URI döner (PDF küçük kalsın, kırık görsel olmasın)."""
    if url in _img_cache:
        return _img_cache[url]
    out = ""
    try:
        import base64, io
        import requests
        from PIL import Image
        r = requests.get(url, headers=S.UA, timeout=12)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        # kırp: kutuya oran olarak sığdır (object-fit: cover gibi)
        tw, th = w, h
        sc = max(tw / im.width, th / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))))
        l, t = (im.width - tw) // 2, (im.height - th) // 2
        im = im.crop((l, t, l + tw, t + th))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=78, optimize=True)
        out = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        out = ""
    _img_cache[url] = out
    return out


def build_html(cards, title_time, corner=None, for_you=None, **ek):
    import report_design as D
    return D.build(cards, title_time, corner, shrink, for_you, **ek)


def find_browser():
    import os
    if os.environ.get("CHROME_PATH"):
        return os.environ["CHROME_PATH"]
    for p in EDGE_PATHS:
        if Path(p).exists():
            return p
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    raise RuntimeError("PDF için Edge/Chrome bulunamadı")


def make_pdf(cards, name=None, corner=None, for_you=None, **ek):
    now = datetime.now(A.TR)
    name = name or f"firsat-radari-{now:%Y%m%d-%H%M}.pdf"
    pdf = OUT / name
    html_doc = build_html(cards, f"{now:%H:%M}", corner, for_you, **ek)
    import sys
    # Linux'ta snap Chromium /tmp'ye yazamaz → geçici klasör proje içinde
    base = None if sys.platform == "win32" else (ROOT / "data" / "tmp")
    if base:
        base.mkdir(parents=True, exist_ok=True)
    td = Path(tempfile.mkdtemp(prefix="fr_", dir=base))
    src = td / "bulten.html"
    tmp_pdf = td / "out.pdf"  # ASCII yol: Edge'in Türkçe karakterli yolda sorun çıkarmaması için
    src.write_text(html_doc, encoding="utf-8")
    import sys
    extra = [] if sys.platform == "win32" else ["--no-sandbox", "--disable-dev-shm-usage"]
    subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", *extra,
                    f"--user-data-dir={td / 'profile'}",
                    "--virtual-time-budget=15000", "--run-all-compositor-stages-before-draw",
                    f"--print-to-pdf={tmp_pdf}", src.as_uri()],
                   check=False, timeout=180, capture_output=True)
    # Edge başlatıcısı hemen döner; PDF arka planda yazılır → dosya boyutu sabitlenene kadar bekle
    last, deadline = -1, time.time() + 120
    while time.time() < deadline:
        size = tmp_pdf.stat().st_size if tmp_pdf.exists() else -1
        if size > 5000 and size == last:
            break
        last = size
        time.sleep(2)
    if not tmp_pdf.exists() or tmp_pdf.stat().st_size < 5000:
        raise RuntimeError("PDF üretilemedi")
    shutil.copyfile(tmp_pdf, pdf)
    shutil.rmtree(td, ignore_errors=True)
    # eski raporları temizle (son 30 kalsın)
    for old in sorted(OUT.glob("*.pdf"))[:-30]:
        old.unlink(missing_ok=True)
    return pdf


def cover_png(pdf):
    """PDF'in kapak sayfasını Telegram önizlemesi için PNG'ye çevirir."""
    try:
        import pymupdf
        doc = pymupdf.open(str(pdf))
        png = doc[0].get_pixmap(dpi=110).tobytes("png")
        doc.close()
        return png
    except Exception:
        return None
