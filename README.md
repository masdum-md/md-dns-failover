# 🌐 MD-DNS-Failover

![Python Version](https://img.shields.io/badge/python-3.8+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Deployment](https://img.shields.io/badge/deployment-Systemd%20%7C%20PM2-orange.svg)
![DNS](https://img.shields.io/badge/DNS-Cloudflare%20API-f38020.svg)
![Author](https://img.shields.io/badge/developer-Mas%20Dum-blueviolet.svg)
![Infrastructure](https://img.shields.io/badge/infrastructure-PT%20Mdigital%20Dinamika%20Sistem-purple.svg)

A lightweight Python daemon that pings your servers or internet lines and automatically repoints Cloudflare DNS **A** records to the highest-priority one still alive, with Telegram alerts.

---

## 🌐 English Documentation

### 📌 Overview & The Problem
Self-hosted servers often have two internet lines or a backup server, but DNS still points to a single IP. When that line goes down, your sites stay offline until someone edits DNS by hand.

`MD-DNS-Failover` does that edit for you. It checks each IP in priority order, switches all configured domains to the next healthy one, and switches back when the primary recovers.

### 🌟 Key Features
* **Multi-IP Priority:** List any number of public IPs; the first healthy one is used.
* **Anti-Flapping:** The status only changes after several consecutive failures or successes.
* **Custom Check Targets:** Ping other addresses to prove a line really works, not just that your own router answers.
* **Multi-Domain, Multi-Zone:** Up to 99 domains, each with an optional token and zone ID of its own.
* **Proxy Control:** Domains containing chosen keywords (such as `vpn`) are set to DNS-only; the rest are proxied.
* **Telegram Alerts:** Notifications on start, failover, recovery and stop.

### ⚙️ How It Works
1. On start, every server is checked and the first healthy one becomes active.
2. Every `CHECK_INTERVAL` seconds, all servers are pinged again.
3. A server is marked down after `FAIL_THRESHOLD` consecutive failures, and up again after `RECOVER_THRESHOLD` consecutive successes.
4. When the active server changes, a Telegram alert is sent and all domains are updated. Failed updates are retried every `DNS_RETRY_INTERVAL` seconds.
5. If every server is down, DNS is left unchanged.

### 🛠️ System Requirements
* Python 3.8 or newer with `python3-venv`, and the `ping` command.
* A domain on Cloudflare whose **A** records already exist. This tool updates records; it does not create them.
* A Cloudflare API token with the `Zone:DNS:Edit` permission for that zone.
* A machine that stays online when the primary line fails, for example one behind a dual-WAN router or on another network.

### 🚀 Installation & Deployment

#### 1. Clone & Configuration
```bash
git clone https://github.com/masdum-md/md-dns-failover.git
cd md-dns-failover
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp config/.env.example config/.env
nano config/.env
```

#### 2. Settings

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SERVER_IPS` | required | Public IPs in priority order, separated by commas |
| `CHECK_TARGETS` | the server's own IP | Addresses to ping per server, in the same order. `+` means all must answer |
| `CF_TOKEN`, `CF_ZONE_ID` | required | Cloudflare credentials used for all domains |
| `CF_DOMAIN_1` … `CF_DOMAIN_99` | at least one | Domains to update |
| `CF_TOKEN_n`, `CF_ZONE_ID_n` | global values | Override for domain number `n` |
| `PROXY_OFF_KEYWORDS` | `vpn,proxy` | Domains containing these words become DNS-only |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | empty | Leave empty to disable alerts |
| `CHECK_INTERVAL` | `10` | Seconds between checks |
| `PING_COUNT`, `PING_TIMEOUT` | `4`, `3` | Pings per check, and timeout in seconds |
| `FAIL_THRESHOLD`, `RECOVER_THRESHOLD` | `3`, `3` | Consecutive results needed to change status |
| `DNS_RETRY_INTERVAL` | `60` | Seconds before retrying a failed DNS update |

> **Running inside the same LAN?** Your router may answer pings to its own public IP even when the internet is down. Set `CHECK_TARGETS` to an address beyond the router, and route that address through the line being tested.

#### 3. Choose Deployment Mode

* **Option A: PM2 Process Manager**
  ```bash
  pm2 start scripts/md_dns_failover.py --name md-dns-failover --interpreter ./venv/bin/python
  pm2 save
  ```
  Commands: `pm2 status md-dns-failover` | `pm2 logs md-dns-failover`

* **Option B: Native Linux Service (Systemd)**: see the [service file](#opsi-2-mode-layanan-linux-systemd) below.

* **Option C: Manual / Debug Mode**
  ```bash
  venv/bin/python scripts/md_dns_failover.py
  ```

---

# 🇮🇩 Dokumentasi Bahasa Indonesia

## 📌 Latar Belakang & Masalah
Server mandiri sering punya dua jalur internet atau satu server cadangan, tetapi DNS tetap mengarah ke satu IP. Begitu jalur itu putus, situs Anda mati sampai ada yang mengubah DNS secara manual.

`MD-DNS-Failover` melakukan perubahan itu secara otomatis. Skrip mengecek setiap IP sesuai urutan prioritas, memindahkan semua domain ke IP berikutnya yang sehat, lalu mengembalikannya saat jalur utama pulih.

---

## 🌟 Fitur Unggulan
* **Multi-IP Berjenjang:** Daftarkan beberapa IP publik; yang dipakai adalah IP sehat dengan prioritas tertinggi.
* **Anti-Flapping:** Status baru berubah setelah beberapa kali gagal atau sukses beruntun.
* **Target Cek Kustom:** Bisa mem-ping alamat lain untuk membuktikan jalur benar-benar hidup, bukan sekadar dijawab router sendiri.
* **Multi-Domain & Multi-Zone:** Hingga 99 domain, masing-masing bisa memakai token dan zone ID sendiri.
* **Kontrol Proxy:** Domain dengan kata kunci tertentu (misalnya `vpn`) dibuat DNS-only, sisanya proxied.
* **Notifikasi Telegram:** Pesan dikirim saat skrip mulai, pindah jalur, pulih, dan berhenti.

---

## ⚙️ Cara Kerja
1. Saat mulai, semua server dicek dan server sehat pertama menjadi aktif.
2. Setiap `CHECK_INTERVAL` detik, semua server di-ping lagi.
3. Server dianggap mati setelah `FAIL_THRESHOLD` kali gagal beruntun, dan pulih setelah `RECOVER_THRESHOLD` kali sukses beruntun.
4. Jika server aktif berganti, notifikasi dikirim dan semua domain diperbarui. Domain yang gagal dicoba lagi tiap `DNS_RETRY_INTERVAL` detik.
5. Jika semua server mati, DNS tidak diubah.

---

## 🛠️ Persyaratan Sistem
* Python 3.8 ke atas beserta `python3-venv`, dan perintah `ping`.
* Domain di Cloudflare yang record **A**-nya sudah ada. Skrip ini hanya memperbarui record, tidak membuatnya.
* Token API Cloudflare dengan izin `Zone:DNS:Edit` untuk zona tersebut.
* Perangkat yang tetap online saat jalur utama putus, misalnya di belakang router dual-WAN atau di jaringan lain.

---

## 🚀 Panduan Instalasi & Deployment

### Langkah 1: Klon Repositori & Konfigurasi
```bash
git clone https://github.com/masdum-md/md-dns-failover.git
cd md-dns-failover
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp config/.env.example config/.env
nano config/.env
```
*(Isi minimal `SERVER_IPS`, `CF_TOKEN`, `CF_ZONE_ID`, dan `CF_DOMAIN_1`.)*

### Langkah 2: Pengaturan

| Variabel | Bawaan | Keterangan |
| :--- | :--- | :--- |
| `SERVER_IPS` | wajib | IP publik sesuai urutan prioritas, dipisah koma |
| `CHECK_TARGETS` | IP server itu sendiri | Alamat yang di-ping per server, urutannya sama. `+` berarti semua harus menjawab |
| `CF_TOKEN`, `CF_ZONE_ID` | wajib | Kredensial Cloudflare untuk semua domain |
| `CF_DOMAIN_1` … `CF_DOMAIN_99` | minimal satu | Domain yang diperbarui |
| `CF_TOKEN_n`, `CF_ZONE_ID_n` | nilai global | Nilai khusus untuk domain nomor `n` |
| `PROXY_OFF_KEYWORDS` | `vpn,proxy` | Domain yang mengandung kata ini menjadi DNS-only |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | kosong | Kosongkan untuk mematikan notifikasi |
| `CHECK_INTERVAL` | `10` | Jeda antar pengecekan (detik) |
| `PING_COUNT`, `PING_TIMEOUT` | `4`, `3` | Jumlah ping per cek dan batas waktunya (detik) |
| `FAIL_THRESHOLD`, `RECOVER_THRESHOLD` | `3`, `3` | Jumlah hasil beruntun sebelum status berubah |
| `DNS_RETRY_INTERVAL` | `60` | Jeda sebelum mengulang update DNS yang gagal (detik) |

> **Dijalankan dari dalam LAN yang sama?** Router bisa menjawab ping ke IP publiknya sendiri walaupun internet putus. Isi `CHECK_TARGETS` dengan alamat di luar router, dan pastikan alamat itu dirutekan lewat jalur yang diuji.

### Langkah 3: Pilih Metode Deployment

#### Opsi 1: Mode PM2 Process Manager
```bash
pm2 start scripts/md_dns_failover.py --name md-dns-failover --interpreter ./venv/bin/python
pm2 save
```
* **Cek Status Proses:** `pm2 status md-dns-failover`
* **Melihat Log Aktivitas:** `pm2 logs md-dns-failover`
* **Restart Layanan:** `pm2 restart md-dns-failover`

#### Opsi 2: Mode Layanan Linux (Systemd)
Buat `/etc/systemd/system/md-dns-failover.service`, lalu sesuaikan `User` dan path-nya:
```ini
[Unit]
Description=MD DNS Failover
Wants=network-online.target
After=network-online.target

[Service]
User=youruser
WorkingDirectory=/opt/md-dns-failover
ExecStart=/opt/md-dns-failover/venv/bin/python -u scripts/md_dns_failover.py
Restart=always
RestartSec=5
KillSignal=SIGINT

[Install]
WantedBy=multi-user.target
```
* **Menyalakan Service:** `sudo systemctl daemon-reload && sudo systemctl enable --now md-dns-failover`
* **Memeriksa Status:** `sudo systemctl status md-dns-failover`
* **Melihat Log Real-time:** `sudo journalctl -u md-dns-failover -f`

#### Opsi 3: Mode Eksekusi Manual / Pengujian
```bash
venv/bin/python scripts/md_dns_failover.py
```

---

## 🔧 Pemecahan Masalah (Troubleshooting)
* **"tidak punya record A di Cloudflare":** Buat dulu record A untuk domain itu di dashboard Cloudflare.
* **"Cloudflare API error":** Periksa `CF_TOKEN`, `CF_ZONE_ID`, dan izin `Zone:DNS:Edit`.
* **Internet putus tetapi server tetap ONLINE:** Kemungkinan router yang menjawab ping. Atur `CHECK_TARGETS`.
* **Server hidup tetapi terbaca FAILED:** Pastikan firewall mengizinkan ICMP (ping).
* **Notifikasi tidak masuk:** Periksa token dan chat ID, dan pastikan Anda sudah mengirim `/start` ke bot.

## ⚠️ Batasan
* Pengecekan memakai ping, jadi layanan web yang mati di server yang masih menyala tidak terdeteksi.
* Hanya record **A** (IPv4) yang didukung, satu record per domain.
* Domain DNS-only memakai TTL 60 detik, sehingga pengunjung bisa butuh waktu tambahan sampai cache DNS mereka habis.

## 🔒 Keamanan
Jangan pernah meng-commit `.env`. Berkas itu berisi token dan sudah dikecualikan lewat `.gitignore`.

---

## 📄 Lisensi
Didistribusikan di bawah [MIT License](LICENSE). Bebas dimodifikasi, didistribusikan, dan diterapkan untuk proyek personal maupun komersial.

---

## ✒️ Legalitas & Pengesahan Proyek

| Peran | Entitas | Deskripsi & Tautan |
| :--- | :--- | :--- |
| **Lead Developer & Architect** | **Makhdum Ibrahim (Mas Dum)** | Infrastructure & Automation Engineer<br>GitHub: [@masdum-md](https://github.com/masdum-md) |
| **Corporate Legal Owner** | **PT MDIGITAL DINAMIKA SISTEM** | IT Operations, Network SLA, Web Infra & RPA<br>Website: [www.mdigital.co.id](https://www.mdigital.co.id) |

<br>

<div align="center">
  <sub><b>© 2026 PT Mdigital Dinamika Sistem. Released under the MIT License.</b></sub><br>
  <sup>Designed with precision for open-source high availability engineering.</sup>
</div>
