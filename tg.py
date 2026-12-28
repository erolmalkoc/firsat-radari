"""Telegram gönderici: günde iki PDF bülten + acil fırsat bildirimi.

.env:
  TELEGRAM_BOT_TOKEN=123456:ABC...   (@BotFather'dan)
  TELEGRAM_CHAT_ID=...               (boşsa bota /start yazan kişiden otomatik bulunur)
"""
import html
import io
import json
import os
import re
from datetime import datetime
from pathlib import Path

import requests

import agents as A

ROOT = Path(__file__).parent
ENV = ROOT / ".env"
STATE = ROOT / "data" / "telegram_state.json"
API = "https://api.telegram.org/bot{}/{}"


def _env():
    d = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip().strip('"')
    return d


def _save_env_value(key, value):
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    lines = [l for l in lines if not l.startswith(key + "=")] + [f"{key}={value}"]
    ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")


HUB = ROOT.parent / "kontrol-odasi"  # Kontrol Odası'nın mevcut botu


def _hub_env():
    d = {}
    p = HUB / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip().strip('"')
    return d


def token():
    # önce kendi .env, yoksa Kontrol Odası botu
    return (os.environ.get("TELEGRAM_BOT_TOKEN") or _env().get("TELEGRAM_BOT_TOKEN")
            or _hub_env().get("TELEGRAM_BOT_TOKEN", ""))


def enabled():
    return bool(token())


def _call(method, **kw):
    r = requests.post(API.format(token(), method), timeout=120, **kw)
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(f"Telegram {method}: {j.get('description')}")
    return j["result"]


def chat_id():
    cid = (os.environ.get("TELEGRAM_CHAT_ID") or _env().get("TELEGRAM_CHAT_ID", "")
           or _hub_env().get("TELEGRAM_CHAT_ID", ""))
    if cid:
        return cid
    try:  # Kontrol Odası'nın kayıtlı sohbet kimliği
        c = json.loads((HUB / "fabrika" / "telegram.json").read_text(encoding="utf-8"))
        if c.get("chatId"):
            return str(c["chatId"])
    except Exception:
        pass
    # bota /start yazan kişiyi bul
    for u in reversed(_call("getUpdates", data={"timeout": 0})):
        msg = u.get("message") or u.get("my_chat_member") or {}
        chat = msg.get("chat") or {}
        if chat.get("id"):
            _save_env_value("TELEGRAM_CHAT_ID", chat["id"])
            return str(chat["id"])
    raise RuntimeError("Sohbet bulunamadı — Telegram'da bota /start yaz")


def _state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"alerted": []}


def _save_state(s):
    STATE.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")


e = lambda s: html.escape(str(s or ""), quote=False)


def card_keys(c):
    return {c["id"]} | {x["link"] for x in c.get("sources", []) if x.get("link")}


def gitti(link):
    """Bu bağlantı daha önce bir bültende gönderildi mi?"""
    return link in _state().get("bulletined", [])


def unsent(cards):
    """Daha önce bültende gönderilmemiş kartlar (aynı olay = ortak kaynak linki)."""
    sent = set(_state().get("bulletined", []))
    return [c for c in cards if not (card_keys(c) & sent)]


def mark_sent(cards):
    st = _state()
    keys = [k for c in cards for k in card_keys(c)]
    st["bulletined"] = (keys + st.get("bulletined", []))[:3000]
    _save_state(st)


def _kisa(t, n):
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def _gorunen(t):
    """Telegram sınırı, etiketler ayıklandıktan sonraki uzunluğa (UTF-16) bakar."""
    return len(html.unescape(re.sub(r"<[^>]+>", "", t)).encode("utf-16-le")) // 2


def caption(cards, reminders=(), corner=None, not_="", limit=1024):
    """PDF'in altındaki kısa özet: günün en önemlileri + bugün/yarın bitenler + günün sözü."""
    tarih = lambda c: f"{c['deadline'][8:10]}.{c['deadline'][5:7]}"
    vakit = "🌙 <b>Akşam özeti</b>" if datetime.now(A.TR).hour >= 17 else "☀️ <b>Sabah özeti</b>"
    bas = [f"{vakit} · {len(cards)} yeni haber"]
    son = ["", e(not_) if not_ else "📄 Tamamı PDF'te."]
    if corner:
        son = ["", f"💬 <i>“{e(_kisa(corner['soz']['metin'], 140))}”</i> — {e(corner['soz']['sahibi'])}"] + son
    if reminders:
        son = ["", "⏰ <b>Yarın bitiyor:</b>"] + [
            f"• {e(_kisa(c['title'], 70))} ({tarih(c)})" for c in list(reminders)[:2]] + son
    orta = []
    for c in sorted(cards, key=lambda c: -c["score"])[:6]:
        dl = f" ⏳ {tarih(c)}" if c.get("deadline") else ""
        ek = ["", f"▪️ <b>{e(_kisa(c['title'], 80))}</b>{dl}", e(_kisa(c.get("summary"), 95))]
        if _gorunen("\n".join(bas + orta + ek + son)) > limit:
            break
        orta += ek
    return "\n".join(bas + orta + son)


def send_report(pdf_path, cards, reminders=(), corner=None, not_=""):
    """Günlük PDF'i, altında kısa özetle TEK mesaj olarak gönderir."""
    with open(pdf_path, "rb") as f:
        return _call("sendDocument",
                     data={"chat_id": chat_id(), "caption": caption(cards, reminders, corner, not_),
                           "parse_mode": "HTML"},
                     files={"document": (Path(pdf_path).name, f, "application/pdf")})


def send_urgent(cards, min_score=9):
    """Daha önce bildirilmemiş, puanı yüksek fırsat/kararları anında gönderir."""
    st = _state()
    sent = 0
    for c in cards:
        if c["score"] < min_score or c.get("kind") not in ("firsat", "karar"):
            continue
        # acil = gerçekten yeni: haber son 24 saatte çıkmış ve süresi dolmamış olmalı
        if not A.is_fresh(c, max_hours=24):
            continue
        key = c["sources"][0]["link"] if c.get("sources") else c["id"]
        if key in st["alerted"] or c["id"] in st["alerted"]:
            continue
        dl = f"\n⏳ <b>Son gün: {c['deadline'][8:10]}.{c['deadline'][5:7]}.{c['deadline'][:4]}</b>" if c.get("deadline") else ""
        det = "\n".join(f"• {e(d)}" for d in (c.get("details") or [])[:3])
        link = c["sources"][0]["link"] if c.get("sources") else ""
        text = (f"🚨 <b>ACİL FIRSAT</b> · {c['score']}/10\n\n<b>{e(c['title'])}</b>\n"
                f"{e(c['summary'])}{dl}\n\n{det}\n\n<a href=\"{e(link)}\">Kaynağa git →</a>")
        cid = chat_id()
        img = None
        if c.get("image"):
            try:
                import report
                data = report.shrink(c["image"], 1000, 560)
                if data:
                    import base64
                    img = base64.b64decode(data.split(",", 1)[1])
            except Exception:
                img = None
        if img and len(text) <= 1024:
            _call("sendPhoto", data={"chat_id": cid, "caption": text, "parse_mode": "HTML"},
                  files={"photo": ("firsat.jpg", io.BytesIO(img), "image/jpeg")})
        else:
            _call("sendMessage", data={"chat_id": cid, "text": text[:4000], "parse_mode": "HTML",
                                       "disable_web_page_preview": False})
        st["alerted"] = ([key, c["id"]] + st["alerted"])[:500]
        sent += 1
    _save_state(st)
    return sent
