"""Fırsat Radarı — yerel web sunucusu + 2 saatte bir çalışan ajan zamanlayıcısı.

Çalıştır:  venv\\Scripts\\python.exe -u app.py   →  http://127.0.0.1:5070
"""
import json
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

import agents as A
import daily
import ekler
import foryou
import ingilizce
import report
import secki
import settings
import tg

# Windows konsolu (cp1254) emoji/ok işaretlerinde çökmesin
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
FEED = DATA / "feed.json"
PORT = int(os.environ.get("FIRSAT_PORT", 5070))  # PORT değil: Kontrol Odası kendi PORT=4000 değerini geçiriyor
KEEP_DAYS = 3

app = Flask(__name__, static_folder="static")
lock = threading.Lock()
scan_lock = threading.Lock()
status = {"running": False, "current": None, "done": [], "started_at": None, "error": None}


def now_utc():
    return datetime.now(timezone.utc)


def load():
    if FEED.exists():
        try:
            return json.loads(FEED.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"cards": [], "runs": [], "last_scan": None}


def save(d):
    tmp = FEED.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FEED)


def merge(feed, agent_id, new_cards, scan_id):
    """Yeni kartları ekler; aynı olayı anlatan (ortak kaynak linki olan) eski kartı
    günceller ama ilk görülme zamanını korur."""
    cards = feed["cards"]
    for nc in new_cards:
        links = {s["link"] for s in nc["sources"]}
        # başka kategoride aynı olay zaten varsa tekrar gösterme
        other = next((c for c in cards if c["agent"] != agent_id
                      and links & {s["link"] for s in c["sources"]}), None)
        if other:
            if other["score"] >= nc["score"]:
                continue
            cards.remove(other)
        old = next((c for c in cards if c["agent"] == agent_id and (
            c["id"] == nc["id"] or links & {s["link"] for s in c["sources"]})), None)
        nc["scan"] = scan_id
        if old:
            nc["first_seen"] = old.get("first_seen", old["found_at"])
            cards.remove(old)
        else:
            nc["first_seen"] = nc["found_at"]
        cards.append(nc)
    # eski kartları temizle (son tarihi gelecekte olan fırsatlar kalır)
    cutoff = now_utc() - timedelta(days=KEEP_DAYS)
    today = datetime.now(A.TR).strftime("%Y-%m-%d")
    feed["cards"] = [c for c in cards if datetime.fromisoformat(c["found_at"]) > cutoff
                     or (c.get("deadline") and c["deadline"] >= today)]


def scan(only=None):
    if not scan_lock.acquire(blocking=False):
        return False
    try:
        scan_id = now_utc().strftime("%Y%m%d%H%M")
        status.update(running=True, done=[], error=None, started_at=now_utc().isoformat())
        run_log = {"id": scan_id, "at": now_utc().isoformat(), "agents": []}
        st = settings.load()
        queue = [ag for ag in A.AGENTS
                 if (ag["id"] == only if only else settings.agent_enabled(ag["id"], st))]
        retried = set()
        while queue:
            ag = queue.pop(0)
            status["current"] = ag["id"]
            try:
                res = A.run_agent(ag)
            except Exception as e:
                traceback.print_exc()
                res = {"agent": ag["id"], "ok": False, "error": str(e)[:300], "cards": []}
            if not res.get("ok") and ag["id"] not in retried:
                retried.add(ag["id"])  # Gemini yoğunsa turun sonunda bir kez daha dene
                queue.append(ag)
                print(f"[{datetime.now():%H:%M}] {ag['id']}: hata ({res.get('error')}) — sonra tekrar denenecek", flush=True)
                time.sleep(3)
                continue
            with lock:
                feed = load()
                if res["cards"]:
                    merge(feed, ag["id"], res["cards"], scan_id)
                run_log["agents"].append({k: v for k, v in res.items() if k != "cards"}
                                         | {"count": len(res["cards"])})
                save(feed)
            if settings.load()["urgent_alerts"] and res["cards"] and tg.enabled():
                try:
                    n = tg.send_urgent(res["cards"])
                    if n:
                        print(f"  → Telegram: {n} acil fırsat gönderildi", flush=True)
                except Exception as e:
                    print(f"  Telegram acil bildirim hatası: {e}", flush=True)
            status["done"].append(ag["id"])
            print(f"[{datetime.now():%H:%M}] {ag['id']}: {len(res['cards'])} kart "
                  f"({res.get('error') or res.get('model')})", flush=True)
            time.sleep(3)  # Gemini hız sınırı için nefes
        with lock:
            feed = load()
            if not only:
                feed["last_scan"] = now_utc().isoformat()
            feed["runs"] = ([run_log] + feed.get("runs", []))[:30]
            save(feed)
        if not only:
            son_editor()
            make_for_you()
            send_bulletin()
        return True
    finally:
        status.update(running=False, current=None)
        scan_lock.release()


def son_editor():
    """Aynı konuyu tek habere indirir, harfleri onarır. Hata olursa kartlar olduğu gibi kalır."""
    status["current"] = "editor"
    for ad, is_ in (("Tekrar temizliği", _tekrarlar), ("Harf onarımı", _harfler)):
        for deneme in (1, 2):  # Gemini yoğunsa bir dakika sonra bir kez daha
            try:
                print(f"[{datetime.now():%H:%M}] {ad}: {is_()}", flush=True)
                break
            except Exception as e:
                print(f"[{datetime.now():%H:%M}] {ad} {'atlandı' if deneme == 2 else 'tekrar denenecek'}: {e}", flush=True)
                if deneme == 1:
                    time.sleep(60)


def _tekrarlar():
    feed = load()
    yeni = tg.unsent([c for c in feed["cards"] if A.is_fresh(c)]) if tg.enabled() else []
    n, tekrar = secki.temizle(feed, yeni, ekler._hafta())
    with lock:
        save(feed)
    if tekrar:
        tg.mark_sent(tekrar)
    return f"{n} kart birleştirildi, {len(tekrar)} kart önceki bültenlerde vardı"


def _harfler():
    feed = load()
    n = secki.harfler([c for c in feed["cards"] if A.is_fresh(c)])
    with lock:
        save(feed)
    return f"{n} metin onarıldı"


def make_for_you():
    """Taramadan sonra kişisel seçkiyi yeniler (site + PDF kapağı)."""
    status["current"] = "foryou"
    live = live_cards()
    yeni = tg.unsent(live) if tg.enabled() else live
    fy = foryou.make(yeni if len(yeni) >= 3 else live)  # önceki bültendekiler tekrar seçilmesin
    if fy:
        with lock:
            feed = load()
            feed["for_you"] = fy
            save(feed)
        print(f"[{datetime.now():%H:%M}] Kişisel seçki: {len(fy['picks'])} haber", flush=True)


def for_you_live(feed=None):
    """Seçkideki kartlardan hâlâ taze olanlar (kart silinmiş/bayatlamışsa düşer)."""
    feed = feed or load()
    fy = feed.get("for_you")
    if not fy:
        return None
    live = {c["id"]: c for c in feed["cards"] if A.is_fresh(c)}
    picks = [p for p in fy["picks"] if p["id"] in live]
    return {**fy, "picks": picks} if picks else None


def live_cards():
    """Bülten için: süresi dolmamış ve taze kartlar."""
    return [c for c in load()["cards"] if A.is_fresh(c)]


def send_bulletin(force=False):
    """Yeni (daha önce gönderilmemiş) kartlarla PDF üretir, Telegram'a yollar.
    Yeni kart yoksa göndermez — aynı haber tekrar gelmesin."""
    live = live_cards()
    fresh = tg.unsent(live) if tg.enabled() else live
    if not fresh and not force:
        print(f"[{datetime.now():%H:%M}] Yeni başlık yok — bülten gönderilmedi", flush=True)
        return None
    cards = fresh or live
    st = settings.load()
    # bulutta tarama gönderim saatinden önce biter: PDF hazırlanır, saati beklenir
    kalan = settings.seconds_to_bulletin(st)
    gonder_at = now_utc() + timedelta(seconds=kalan)
    bekle = bool(os.environ.get("FIRSAT_BEKLE")) and not force and kalan <= 90 * 60
    if not force and tg.enabled() and (not st["telegram_bulletin"] or not (
            bekle or settings.bulletin_due(load().get("last_bulletin"), st))):
        # saati gelmedi / bülten kapalı: haberler birikir (gönderilmedi olarak kalır)
        with lock:
            feed = load()
            feed["bulletin_pending"] = bool(st["telegram_bulletin"])
            save(feed)
        print(f"[{datetime.now():%H:%M}] Bülten bekletildi ({len(fresh)} yeni başlık"
              f"{', bülten saatini bekliyor' if st['telegram_bulletin'] else ', bülten kapalı'})", flush=True)
        return None
    try:
        status["current"] = "pdf"
        corner = daily.get(live)  # sabah ve akşam için birer kez üretilir
        fy = for_you_live()
        if fy:  # kapakta yalnız bu bültendeki haberler
            ids = {c["id"] for c in cards}
            fy["cards"], fy["picks"] = cards, [p for p in fy["picks"] if p["id"] in ids]
            fy = fy if fy["picks"] else None
        an = datetime.now(A.TR)
        takvim = ekler.takvim(live) if an.hour < 17 else None  # sabah bülteni
        pazar = ekler.pazar(cards) if an.weekday() == 6 and an.hour >= 17 else None  # pazar akşamı
        ing = ingilizce.bolum(an)  # sabah yeni kelimeler, akşam tekrar testi
        pdf = report.make_pdf(cards, corner=corner, for_you=fy, takvim=takvim, pazar=pazar, ing=ing)
        print(f"[{datetime.now():%H:%M}] PDF hazır: {pdf.name} ({len(cards)} başlık)", flush=True)
        if tg.enabled():
            if bekle:
                kalan = (gonder_at - now_utc()).total_seconds()
                print(f"  gönderim saatine {max(0, kalan) / 60:.0f} dk var, bekleniyor", flush=True)
                time.sleep(max(0, kalan))
            # yarın biten eski fırsat yalnız akşam bülteninde, bir kez hatırlatılır
            now = datetime.now(A.TR)
            yarin = (now + timedelta(days=1)).strftime("%Y-%m-%d")
            reminders = [c for c in live if c not in cards and c.get("deadline") == yarin] if now.hour >= 17 else []
            tg.send_report(pdf, cards, reminders, corner,
                           "🗓 Haftanın özeti ve mini test de PDF'te." if pazar else
                           f"🗣 {len(ing['yeni'])} yeni İngilizce kelime de PDF'te." if ing and ing.get("yeni") else
                           "🗣 İngilizce kelime testi de PDF'te." if ing else "")
            tg.mark_sent(cards)
            ekler.hafta_kaydet(cards)
            print("  → Telegram: bülten gönderildi", flush=True)
        with lock:
            feed = load()
            feed["bulletin_pending"] = False
            feed["last_bulletin"] = now_utc().isoformat()
            save(feed)
        return pdf
    except Exception as e:
        traceback.print_exc()
        status["error"] = f"Bülten: {e}"
        return None


def next_scan_at(feed=None, st=None):
    feed, st = feed or load(), st or settings.load()
    last = feed.get("last_scan")
    if not st["auto_scan"]:
        return None
    return (datetime.fromisoformat(last) + timedelta(hours=st["interval_hours"])) if last else now_utc()


def scheduler():
    while True:
        st = settings.load()
        feed = load()
        nxt = next_scan_at(feed, st)
        due = nxt is not None and now_utc() >= nxt
        # sessiz saat bitti ve bekleyen bülten var → hemen gönder
        if (not due and feed.get("bulletin_pending") and settings.bulletin_due(feed.get("last_bulletin"), st)
                and not status["running"]):
            try:
                send_bulletin()
            except Exception:
                traceback.print_exc()
        if due:
            print(f"[{datetime.now():%H:%M}] Tarama başlıyor…", flush=True)
            try:
                scan()
            except Exception:  # zamanlayıcı asla ölmesin
                traceback.print_exc()
        time.sleep(60)


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/feed")
def api_feed():
    return jsonify(feed_payload())


def feed_payload():
    feed = load()
    last = feed.get("last_scan")
    st = settings.load()
    nxt = next_scan_at(feed, st)
    nxt = nxt.isoformat() if nxt else None
    latest_scan = feed["runs"][0]["id"] if feed.get("runs") else None
    return {
        "agents": [{k: a[k] for k in ("id", "name", "emoji")} for a in A.AGENTS],
        "cards": [c for c in feed["cards"] if A.is_fresh(c)],
        "last_scan": last,
        "next_scan": nxt,
        "latest_scan": latest_scan,
        "runs": feed.get("runs", [])[:5],
        "daily": daily.latest(),
        "status": status,
        "settings": st,
        "telegram": tg.enabled(),
        "last_bulletin": feed.get("last_bulletin"),
        "for_you": for_you_live(feed),
        "bulletin_pending": feed.get("bulletin_pending", False),
        "agents_all": [{"id": a["id"], "name": a["name"], "emoji": a["emoji"],
                        "queries": a["queries"], "watchlist": bool(a.get("watchlist"))}
                       for a in A.AGENTS],
    }


@app.post("/api/scan")
def api_scan():
    only = request.args.get("agent")
    if status["running"]:
        return jsonify({"ok": False, "msg": "Tarama zaten sürüyor"}), 409
    threading.Thread(target=scan, kwargs={"only": only}, daemon=True).start()
    return jsonify({"ok": True})


@app.post("/api/bulletin")
def api_bulletin():
    pdf = send_bulletin(force=True)
    if not pdf:
        return jsonify({"ok": False, "error": status.get("error")}), 500
    return jsonify({"ok": True, "pdf": pdf.name, "telegram": tg.enabled()})


@app.get("/api/report/<name>")
def api_report(name):
    return send_from_directory(report.OUT, name)


def _local_origin():
    o = request.headers.get("Origin")
    return not o or o in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")


@app.get("/api/settings")
def api_settings_get():
    return jsonify(settings.load())


@app.post("/api/settings")
def api_settings_post():
    if not _local_origin():
        return jsonify({"ok": False, "error": "origin"}), 403
    try:
        return jsonify({"ok": True, "settings": settings.save(request.get_json(force=True) or {})})
    except (ValueError, TypeError) as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.get("/api/status")
def api_status():
    return jsonify(status)


if __name__ == "__main__":
    threading.Thread(target=scheduler, daemon=True).start()
    print(f"Fırsat Radarı → http://127.0.0.1:{PORT}  (her {settings.load()['interval_hours']:g} saatte bir tarama)",
          flush=True)
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
