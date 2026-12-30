import os
import sys
import time
import platform
import subprocess

import requests
from dotenv import load_dotenv

# =============================================================================
# SMART ENV AUTO-DETECT (CORPORATE STRUCTURE EDITION)
# =============================================================================
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
custom_env_path = sys.argv[1] if len(sys.argv) > 1 else None

env_candidates = [
    custom_env_path,
    os.path.join(project_root, "config", ".env"), 
    os.path.join(project_root, ".env"),            
    os.path.join(script_dir, ".env"),              
    ".env"
]

env_loaded = False
for env_path in env_candidates:
    if env_path and os.path.exists(env_path):
        load_dotenv(env_path)
        env_loaded = True
        if env_path != custom_env_path:
            # Pelengkap opsional di root proyek; tidak menimpa nilai yang sudah terbaca
            load_dotenv(os.path.join(project_root, ".env"))
        break

if not env_loaded:
    load_dotenv()


# =============================================================================
# CONFIGURATION / KONFIGURASI
# =============================================================================

raw_ips = os.getenv("SERVER_IPS", "")
SERVER_IPS = [ip.strip() for ip in raw_ips.split(",") if ip.strip()]

if not SERVER_IPS:
    if os.getenv("PRIMARY_IP"):
        SERVER_IPS.append(os.getenv("PRIMARY_IP"))
    if os.getenv("BACKUP_IP"):
        SERVER_IPS.append(os.getenv("BACKUP_IP"))

CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "10"))
PING_COUNT = int(os.getenv("PING_COUNT", "4"))
PING_TIMEOUT = int(os.getenv("PING_TIMEOUT", "3"))
FAIL_THRESHOLD = int(os.getenv("FAIL_THRESHOLD", "3"))        # gagal beruntun sebelum dianggap mati
RECOVER_THRESHOLD = int(os.getenv("RECOVER_THRESHOLD", "3"))  # sukses beruntun sebelum dianggap pulih
DNS_RETRY_INTERVAL = int(os.getenv("DNS_RETRY_INTERVAL", "60"))

# Alamat yang harus menjawab agar sebuah jalur dianggap hidup.
# IP publik saja sering tidak cukup: dari dalam LAN, IP itu bisa dijawab router/modem sendiri.
# Atur di .env: CHECK_TARGETS="ip1+ip2, ip3" (urutan sama dengan SERVER_IPS).
# Jika kosong, yang dicek adalah IP servernya sendiri.
_raw_targets = [t.strip() for t in os.getenv("CHECK_TARGETS", "").split(",")]
CHECK_TARGETS = {}
for _i, _ip in enumerate(SERVER_IPS):
    _custom = _raw_targets[_i] if _i < len(_raw_targets) else ""
    CHECK_TARGETS[_ip] = [t.strip() for t in _custom.split("+") if t.strip()] or [_ip]

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

CF_TOKEN_GLOBAL = os.getenv("CF_TOKEN")
CF_ZONE_ID_GLOBAL = os.getenv("CF_ZONE_ID")

raw_keywords = os.getenv("PROXY_OFF_KEYWORDS", "vpn,proxy")
PROXY_OFF_KEYWORDS = [kw.strip().lower() for kw in raw_keywords.split(",") if kw.strip()]

DOMAINS = []
for i in range(1, 100):
    domain_name = os.getenv(f"CF_DOMAIN_{i}")
    if not domain_name:
        continue
        
    token = os.getenv(f"CF_TOKEN_{i}", CF_TOKEN_GLOBAL)
    zone_id = os.getenv(f"CF_ZONE_ID_{i}", CF_ZONE_ID_GLOBAL)
    
    if domain_name and token and zone_id:
        DOMAINS.append({
            "name": domain_name,
            "token": token,
            "zone_id": zone_id
        })


# =============================================================================
# CORE FUNCTIONS / FUNGSI UTAMA
# =============================================================================

def mask_domain(domain_str):
    """
    Menyensor nama domain untuk keamanan tampilan log terminal.
    Contoh: www.example.co.id menjadi w***.e*****.co.id
    """
    parts = domain_str.split('.')
    if len(parts) > 2:
        # Sensor bagian sub dan nama domain utama
        masked_sub = parts[0][:1] + '***'
        masked_name = parts[1][:1] + '*****'
        return f"{masked_sub}.{masked_name}." + ".".join(parts[2:])
    return "protected-domain.com"

def print_banner():
    banner = r"""
     __  __  ____    ____   _   _  ____  
    |  \/  ||  _ \  |  _ \ | \ | |/ ___| 
    | |\/| || | | | | | | ||  \| |\___ \ 
    | |  | || |_| | | |_| || |\  | ___) |
    |_|  |_||____/  |____/ |_| \_||____/ 
         F A I L O V E R   S Y S T E M
==============================================
        MULTI-IP-API-DNS-ZONE ID V 1.0
==============================================
"""
    print(banner.strip('\n'))

def send_telegram_notification(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False
        
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False

def ping_server(ip):
    is_windows = platform.system().lower() == "windows"
    param = "-n" if is_windows else "-c"
    timeout_param = "-w" if is_windows else "-W"
    
    timeout_val = str(PING_TIMEOUT * 1000) if is_windows else str(PING_TIMEOUT)
    command = ["ping", param, str(PING_COUNT), timeout_param, timeout_val, ip]
    
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=PING_TIMEOUT + 5
        )
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        return False
    except Exception:
        return False

def check_server(ip):
    """Jalur hidup jika semua alamat ceknya menjawab."""
    return all(ping_server(target) for target in CHECK_TARGETS[ip])


class Health:
    """Status jalur; baru berubah setelah beberapa hasil beruntun."""

    def __init__(self, up):
        self.up = up
        self.streak = 0  # jumlah hasil beruntun yang berlawanan dengan status sekarang

    def update(self, ok):
        if ok == self.up:
            self.streak = 0
            return self.up
        self.streak += 1
        if self.streak >= (RECOVER_THRESHOLD if ok else FAIL_THRESHOLD):
            self.up, self.streak = ok, 0
        return self.up


def get_dns_record(domain_conf):
    """Return (status, record_id, ip); status: ok, missing, atau error."""
    headers = {
        "Authorization": f"Bearer {domain_conf['token']}",
        "Content-Type": "application/json"
    }
    url = f"https://api.cloudflare.com/client/v4/zones/{domain_conf['zone_id']}/dns_records?type=A&name={domain_conf['name']}"
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        data = response.json()
        if data.get('success'):
            if len(data['result']) > 0:
                return 'ok', data['result'][0]['id'], data['result'][0]['content']
            else:
                return 'missing', None, None
        else:
            return 'error', None, None
    except (requests.exceptions.RequestException, ValueError):
        return 'error', None, None

def update_dns(domain_conf, record_id, new_ip, proxied=False):
    headers = {
        "Authorization": f"Bearer {domain_conf['token']}",
        "Content-Type": "application/json"
    }
    url = f"https://api.cloudflare.com/client/v4/zones/{domain_conf['zone_id']}/dns_records/{record_id}"
    payload = {
        "type": "A",
        "name": domain_conf['name'],
        "content": new_ip,
        "ttl": 60,
        "proxied": proxied
    }
    
    try:
        response = requests.put(url, headers=headers, json=payload, timeout=10)
        data = response.json()
        return data.get('success', False)
    except requests.exceptions.RequestException:
        return False


def sync_domains(target_ip, server_rank):
    """Arahkan semua domain ke target_ip. Return True jika semua berhasil/sudah sesuai."""
    all_ok = True
    for domain in DOMAINS:
        safe_domain_name = mask_domain(domain['name'])
        status, record_id, current_dns_ip = get_dns_record(domain)

        if status == "missing":
            # Mengulang tidak akan membantu; record A harus dibuat dulu di Cloudflare
            print(f"  [SKIP] {safe_domain_name} tidak punya record A di Cloudflare")
            continue
        if status == "error":
            print(f"  [FAIL] Cloudflare API error untuk {safe_domain_name}")
            all_ok = False
            continue

        if current_dns_ip == target_ip:
            print(f"  [INFO] {safe_domain_name} sudah mengarah ke IP Server {server_rank}")
            continue

        use_proxy = not any(kw in domain['name'].lower() for kw in PROXY_OFF_KEYWORDS)
        if update_dns(domain, record_id, target_ip, proxied=use_proxy):
            proxy_status = "Proxied" if use_proxy else "DNS-Only"
            print(f"  [SUCCESS] {safe_domain_name} updated. ({proxy_status})")
        else:
            print(f"  [FAIL] Could not update {safe_domain_name}")
            all_ok = False
    return all_ok


# =============================================================================
# MAIN MONITORING LOOP / LOOP MONITORING UTAMA
# =============================================================================

def main():
    print_banner()
    
    if not SERVER_IPS:
        print("[ERROR] No IPs configured in SERVER_IPS!")
        return
        
    if not DOMAINS:
         print("[ERROR] No valid domains found in .env!")
         return

    masked_server_list = [f"Server {i+1} (IP Public Sensor x.x.x.x)" for i in range(len(SERVER_IPS))]
    
    print("[INIT] Server Priority List:")
    for s_name in masked_server_list:
        print(f"       -> {s_name}")
        
    print("[INIT] Checking initial server status...")
    
    active_ip = None
    server_rank = 0
    health = {}

    for index, ip in enumerate(SERVER_IPS):
        health[ip] = Health(any(check_server(ip) for _ in range(FAIL_THRESHOLD)))
        if health[ip].up and not active_ip:
            active_ip = ip
            server_rank = index + 1

    if active_ip:
        status_text = f"✅ ONLINE (Using Server {server_rank})"
    else:
        active_ip = SERVER_IPS[0]
        status_text = "⚠️️ ALL SERVERS DOWN (Stuck on Server 1)"

    start_msg = (
        "🚀 <b>MD DNS FAILOVER STARTED</b>\n\n"
        f"<b>Current Status:</b> {status_text}\n"
        f"<b>Active IP:</b> <code>{active_ip}</code>\n"
        f"<b>Servers Monitored:</b> {len(SERVER_IPS)}\n"
        f"<b>Domains Monitored:</b> {len(DOMAINS)}"
    )
    send_telegram_notification(start_msg)
    
    last_active_ip = active_ip
    dns_synced = False  # sinkronkan DNS saat startup
    next_sync = 0
    
    print(f"[INIT] System started. Status: {status_text}")
    print("-" * 64)

    try:
        while True:
            time.sleep(CHECK_INTERVAL)
            new_active_ip = None
            
            for index, ip in enumerate(SERVER_IPS):
                ok = check_server(ip)
                up = health[ip].update(ok)
                result = "ONLINE" if ok else "FAILED (RTO)"
                note = ""
                if health[ip].streak:
                    need = RECOVER_THRESHOLD if ok else FAIL_THRESHOLD
                    note = f" ({health[ip].streak}/{need} sebelum status berubah)"
                print(f"[{time.strftime('%H:%M:%S')}] Pinging Server {index+1} (IP Public Sensor x.x.x.x) {result}{note}", flush=True)
                if up and not new_active_ip:
                    new_active_ip = ip

            if not new_active_ip:
                print(f"[{time.strftime('%H:%M:%S')}] [ALERT] ALL SERVERS DOWN! Waiting for next cycle...")
                continue
            
            ip_changed = new_active_ip != last_active_ip
            new_server_rank = SERVER_IPS.index(new_active_ip) + 1

            if ip_changed:
                if new_server_rank == 1:
                    msg = (
                        "✅ <b>RECOVERY DETECTED (SERVER 1)</b>\n\n"
                        "Status: <b>ONLINE</b>\n"
                        f"Active IP: <code>{new_active_ip}</code>\n"
                        "Action: Routing traffic back to Primary Server."
                    )
                else:
                    msg = (
                        f"🚨 <b>FAILOVER ALERT (SERVER {new_server_rank})</b>\n\n"
                        "Status: <b>SWITCHED TO BACKUP</b>\n"
                        f"New Active IP: <code>{new_active_ip}</code>\n"
                        f"Action: Routing traffic to Backup Server {new_server_rank}."
                    )
                send_telegram_notification(msg)
                last_active_ip = new_active_ip
                dns_synced = False
                next_sync = 0

            # Sinkronisasi DNS; diulang tiap siklus sampai semua domain berhasil
            if not dns_synced and time.monotonic() >= next_sync:
                print("-" * 64)
                print(f"[ACTION] Updating DNS to Server {new_server_rank}...")
                dns_synced = sync_domains(new_active_ip, new_server_rank)
                if not dns_synced:
                    next_sync = time.monotonic() + DNS_RETRY_INTERVAL
                    print(f"  [RETRY] Ada domain gagal, dicoba lagi dalam {DNS_RETRY_INTERVAL} detik.")
                print("-" * 64)

    except KeyboardInterrupt:
        print("\n[STOP] Script halted by user.")
    except Exception as e:
        print(f"\n[CRASH] Script crashed unexpectedly: {e}")
    finally:
        stop_msg = (
            "🛑 <b>MONITOR STOPPED</b>\n\n"
            "Script has been terminated.\n"
            "Failover protection is <b>OFF</b>."
        )
        send_telegram_notification(stop_msg)
        print("[EXIT] Goodbye.")

if __name__ == "__main__":
    main()