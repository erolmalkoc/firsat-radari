# Fırsat Radarı'nı Oracle Cloud'da 7/24 çalıştırma

Bilgisayar kapalıyken de 2 saatte bir tarar ve Telegram'a PDF yollar.

## 1. Sunucuyu aç (Oracle panelinde, senin yapacağın kısım)
1. cloud.oracle.com → **Create a VM instance**
2. Image: **Ubuntu 24.04** (veya 22.04)
3. Shape: **Ampere (VM.Standard.A1.Flex)**, 1 OCPU + 6 GB yeter.
   "Out of capacity" hatası verirse birkaç saat sonra tekrar dene ya da
   **VM.Standard.E2.1.Micro** (AMD, o da Always Free) seç.
4. **SSH key**: "Generate a key pair" → iki dosyayı da indir, kaybetme.
5. Create → sunucunun **Public IP** adresini not et.
   Ek port açmana GEREK YOK: site dışarıya açılmaz, yalnız SSH ile bakılır.

## 2. Projeyi sunucuya kopyala (Windows PowerShell)
```powershell
cd $HOME\OneDrive\Masaüstü
tar --exclude=venv --exclude=__pycache__ --exclude=data/reports -czf firsat.tgz firsat-radari
scp -i C:\yol\ssh-key.key firsat.tgz ubuntu@SUNUCU_IP:~
ssh -i C:\yol\ssh-key.key ubuntu@SUNUCU_IP
```

## 3. Sunucuda kur (tek komut)
```bash
tar xzf firsat.tgz && bash firsat-radari/deploy/oracle-kurulum.sh
```
Anahtarları soracak (Gemini, Telegram). Ekranda görünmezler, sunucuda `.env` dosyasında kalırlar.

## 4. Siteye ve ayarlara bak
```powershell
ssh -i C:\yol\ssh-key.key -L 5070:127.0.0.1:5070 ubuntu@SUNUCU_IP
```
Bu pencere açıkken tarayıcıda http://localhost:5070 → ⚙ Ayarlar.

## Önemli
- Sunucu çalışırken **bilgisayardaki radarı kapat** (Kontrol Odası → Haber Merkezi → Durdur),
  yoksa iki yerden bülten gelir.
- Site bilerek internete açılmıyor: ayar panelinde şifre yok, SSH tüneli güvenli yol.
- Güncelleme: yeni dosyaları aynı şekilde kopyala, sonra `sudo systemctl restart firsat-radari`.
