#!/usr/bin/env bash
# Fırsat Radarı — Oracle Cloud (Ubuntu 22.04/24.04, Always Free) kurulumu.
# Sunucuda:  bash oracle-kurulum.sh
# Önce proje klasörünü sunucuya kopyala (bkz. docs/oracle.md), sonra bu betiği o klasörde çalıştır.
set -euo pipefail
cd "$(dirname "$0")/.."
APP_DIR="$(pwd)"

echo "== Paketler (Python, Chromium, Türkçe/emoji yazı tipleri)"
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip chromium-browser fonts-noto-core fonts-noto-color-emoji tzdata \
  || sudo apt-get install -y python3-venv python3-pip chromium fonts-noto-core fonts-noto-color-emoji tzdata
sudo timedatectl set-timezone Europe/Istanbul || true

echo "== Python ortamı"
python3 -m venv venv
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  echo "== .env oluşturuluyor — anahtarları sen gir (ekranda görünmez)"
  read -rsp "GEMINI_API_KEY: " G; echo
  read -rsp "TELEGRAM_BOT_TOKEN: " T; echo
  read -rp  "TELEGRAM_CHAT_ID: " C
  printf 'GEMINI_API_KEY=%s\nTELEGRAM_BOT_TOKEN=%s\nTELEGRAM_CHAT_ID=%s\n' "$G" "$T" "$C" > .env
  chmod 600 .env
fi

echo "== systemd servisi (açılışta başlar, çökerse yeniden başlar)"
sed -e "s|__DIR__|$APP_DIR|g" -e "s|__USER__|$USER|g" deploy/firsat-radari.service \
  | sudo tee /etc/systemd/system/firsat-radari.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now firsat-radari
sleep 3
systemctl --no-pager status firsat-radari | head -12
echo
echo "Tamam. Kayıtlar:  journalctl -u firsat-radari -f"
echo "Siteyi kendi bilgisayarından aç:  ssh -L 5070:127.0.0.1:5070 ubuntu@SUNUCU_IP   →  http://localhost:5070"
