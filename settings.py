"""Siteden değiştirilebilen ayarlar (data/settings.json).
Koda dokunmadan: tarama sıklığı, Telegram, sessiz saatler, ajanlar, takip listesi."""
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

FILE = Path(__file__).parent / "data" / "settings.json"
_lock = threading.Lock()

DEFAULTS = {
    "auto_scan": True,            # 2 saatlik otomatik tarama açık mı
    "interval_hours": 2,          # tarama sıklığı (1-12 saat)
    "telegram_bulletin": True,    # tur sonunda PDF bülten gönder
    "urgent_alerts": False,       # tekli "acil fırsat" mesajları (varsayılan kapalı)
    "bulletin_hour": 7,           # günde TEK bülten: bu saatten (TR) sonraki ilk taramada gider
    "quiet_start": 0,             # bu saatler arasında Telegram'a gönderme (0-23, TR saati)
    "quiet_end": 7,               #   — haberler birikir, sessizlik bitince tek PDF gider
    "watchlist": [],              # siteden ya da FIRSAT_SETTINGS ile doldurulur
    "agents": {},                 # {"moda": {"enabled": false, "extra_queries": ["..."]}}
    "profile": {                  # kişisel seçki için; gerçek değerler depoya konmaz
        "name": "Okur",
        "interests": ["ekonomi ve borsa", "fırsatlar", "bilim ve uzay", "teknoloji", "felsefe"],
    },
}


def load():
    try:  # bulutta ayarlar gizli FIRSAT_SETTINGS değişkeninden gelir
        d = json.loads(os.environ.get("FIRSAT_SETTINGS") or FILE.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    out = {**DEFAULTS, **{k: v for k, v in d.items() if k in DEFAULTS}}
    out["agents"] = d.get("agents") or {}
    out["profile"] = {**DEFAULTS["profile"], **(d.get("profile") or {})}
    return out


def _clean_list(v, n=30, ln=60, upper=False):
    if isinstance(v, str):
        v = v.replace("\n", ",").split(",")
    items = []
    for x in v or []:
        x = str(x).strip()[:ln]
        if upper:
            x = x.upper()
        if x and x not in items:
            items.append(x)
    return items[:n]


def save(patch):
    """Gelen değerleri doğrular, birleştirir, kaydeder."""
    with _lock:
        s = load()
        for k in ("auto_scan", "telegram_bulletin", "urgent_alerts"):
            if k in patch:
                s[k] = bool(patch[k])
        if "interval_hours" in patch:
            s["interval_hours"] = min(12, max(1, float(patch["interval_hours"])))
        for k in ("bulletin_hour", "quiet_start", "quiet_end"):
            if k in patch:
                s[k] = int(patch[k]) % 24
        if "watchlist" in patch:
            s["watchlist"] = _clean_list(patch["watchlist"], n=20, ln=10, upper=True)
        if isinstance(patch.get("profile"), dict):
            pr = patch["profile"]
            if "name" in pr:
                s["profile"]["name"] = str(pr["name"]).strip()[:30] or "Okur"
            if "interests" in pr:
                s["profile"]["interests"] = _clean_list(pr["interests"], n=20, ln=80)
        if isinstance(patch.get("agents"), dict):
            for aid, cfg in patch["agents"].items():
                cur = s["agents"].setdefault(aid, {})
                if "enabled" in cfg:
                    cur["enabled"] = bool(cfg["enabled"])
                if "extra_queries" in cfg:
                    cur["extra_queries"] = _clean_list(cfg["extra_queries"], n=12)
        FILE.parent.mkdir(exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(FILE)
        return s


def bulletin_due(last, s=None, now=None):
    """Bugünün (TR) bülteni henüz gitmediyse ve saati geldiyse True."""
    s = s or load()
    tr = timezone(timedelta(hours=3))
    now = now or datetime.now(tr)
    if quiet_now(s, now) or now.hour < s["bulletin_hour"]:
        return False
    return not last or datetime.fromisoformat(last).astimezone(tr).date() < now.date()


def agent_enabled(aid, s=None):
    s = s or load()
    return s["agents"].get(aid, {}).get("enabled", True)


def quiet_now(s=None, now=None):
    """Sessiz saatte mi? (TR saati). Başlangıç=bitiş ise sessiz saat yok."""
    s = s or load()
    a, b = s["quiet_start"], s["quiet_end"]
    if a == b:
        return False
    h = (now or datetime.now(timezone(timedelta(hours=3)))).hour  # TR saati (bulutta da)
    return a <= h < b if a < b else (h >= a or h < b)
