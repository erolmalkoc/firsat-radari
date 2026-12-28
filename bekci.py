"""Saat bekçisi (.github/workflows/saat.yml): GitHub zamanlamaları saatlerce gecikebildiği için
her saat uyanır, bülten saati yaklaştıysa bekler ve taramayı tam zamanında başlatır."""
import json
import os
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import settings

ONCE = 45 * 60      # tarama, gönderimden bu kadar önce başlar
PENCERE = 5 * 3600  # bülten saatine bundan az kaldıysa bekle (iş sınırı 6 saat)


def karar(now, last_bulletin, last_scan, s):
    """Taramaya kadar beklenecek saniye; None = şimdilik iş yok."""
    kalan = settings.seconds_to_bulletin(s, now)
    if kalan <= PENCERE:
        return max(0, kalan - ONCE)
    taze = last_scan and now - datetime.fromisoformat(last_scan) < timedelta(hours=2)
    return 0 if settings.bulletin_due(last_bulletin, s, now) and not taze else None


def tarama_suruyor():
    out = subprocess.run(["gh", "run", "list", "--workflow", "tarama.yml", "--limit", "5", "--json", "status"],
                         capture_output=True, text=True, check=True).stdout
    return any(r["status"] != "completed" for r in json.loads(out))


if __name__ == "__main__":
    feed = json.loads((Path(__file__).parent / "data" / "feed.json").read_text(encoding="utf-8"))
    bekle = karar(datetime.now(settings.TR), feed.get("last_bulletin"), feed.get("last_scan"), settings.load())
    if bekle is None:
        print("Bülten saatine çok var, iş yok")
    elif tarama_suruyor():
        print("Tarama zaten sürüyor")
    else:
        print(f"Tarama {bekle / 60:.0f} dk sonra başlatılacak", flush=True)
        time.sleep(bekle)
        if tarama_suruyor():
            print("Tarama zaten sürüyor")
        else:
            subprocess.run(["gh", "workflow", "run", "tarama.yml", "--ref", "main"], check=True)
            print("Tarama başlatıldı", flush=True)
            time.sleep(60)  # sıradaki bekçi yeni taramayı görsün
