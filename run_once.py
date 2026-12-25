"""Bulut (GitHub Actions) için tek seferlik çalıştırma:
tüm ajanları tarar, yeni başlık varsa PDF bülteni Telegram'a yollar,
sonra GitHub Pages için statik siteyi (site/) üretir.

    python run_once.py            # tarama + bülten + site
    python run_once.py --site     # sadece siteyi yeniden üret
    python run_once.py --temizle  # kişisel seçkiyi feed.json'dan sil
"""
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import app

os.environ.setdefault("FIRSAT_BEKLE", "1")  # PDF 09:30 / 21:30 saatini bekler

ROOT = Path(__file__).parent
SITE = ROOT / "site"


def build_site():
    SITE.mkdir(exist_ok=True)
    shutil.copy(ROOT / "static" / "index.html", SITE / "index.html")
    payload = app.feed_payload()
    # site ve depo herkese açık: kişisel seçki, ilgi alanları ve takip listesi yayınlanmaz
    payload.pop("for_you", None)
    payload["settings"] = {k: payload["settings"][k] for k in ("auto_scan", "interval_hours")}
    payload["settings"]["interval_hours"] = 12  # tarama.yml zamanlaması
    n = datetime.now(timezone.utc).replace(minute=10, second=0, microsecond=0)
    while n <= datetime.now(timezone.utc) or n.hour not in (5, 17):
        n += timedelta(hours=1)
    payload["next_scan"] = n.isoformat()
    payload["status"] = {"running": False, "current": None, "done": [], "error": None}
    (SITE / "feed.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    (SITE / ".nojekyll").write_text("")
    print(f"Site hazır: {len(payload['cards'])} kart", flush=True)


def scrub():
    """Kişisel seçkiyi depoya girecek kayıttan siler (kaydetme adımından önce çalışır)."""
    feed = app.load()
    feed.pop("for_you", None)
    app.save(feed)


if __name__ == "__main__":
    if "--temizle" in sys.argv:
        scrub()
        sys.exit()
    if "--site" not in sys.argv:
        app.scan()
        if app.status.get("error"):
            print("Uyarı:", app.status["error"], flush=True)
    build_site()
