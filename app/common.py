"""共用設定與網路協定（教師端、學生端都會用到）"""
import io
import json
import re
import socket
import struct
import sys
import time

from PIL import Image

APP_NAME = "教室廣播監看"
VERSION = "1.3.0"          # 改版時記得同步改 index.html 的版本說明

TCP_PORT = 50000          # 主要連線用
UDP_PORT = 50001          # 自動尋找教師端用（廣播信標）
BEACON = b"CLASSROOM_TEACHER_V1"

# 訊息種類
T_HELLO = 1         # 學生 -> 教師：自我介紹（電腦名稱）
T_THUMB = 2         # 學生 -> 教師：目前畫面（JPEG）
T_BCAST_START = 3   # 教師 -> 學生：開始廣播
T_BCAST_FRAME = 4   # 教師 -> 學生：廣播畫面（JPEG）
T_BCAST_STOP = 5    # 教師 -> 學生：停止廣播
T_MSG = 6           # 教師 -> 學生：文字訊息
T_CONFIG = 7        # 教師 -> 學生：調整傳畫面的頻率與大小（JSON）
T_PROBE = 8         # 學生 -> 教師：「你是教師端嗎？」；教師回 T_PROBE + BEACON 後關閉
T_SHUTDOWN = 9      # 教師 -> 學生：老師關閉教師端（下課），學生端跟著關閉

# ---- 依人數自動調整（20～40 台教室版） ----
# 學生傳給老師的監看畫面：人越多，傳得越小、越慢，避免塞爆網路與老師電腦
def thumb_profile(n):
    if n <= 10:
        return {"interval": 1.0, "width": 1024, "quality": 50}
    if n <= 20:
        return {"interval": 1.5, "width": 800, "quality": 45}
    return {"interval": 2.0, "width": 640, "quality": 45}


# 老師點開放大看的那一台：暫時調成清楚、快速
FOCUS_PROFILE = {"interval": 0.5, "width": 1280, "quality": 60}

# 廣播畫質：(寬度, JPEG 品質, 每秒張數)
BCAST_PRESETS = {
    "清晰": (1920, 70, 6),
    "標準": (1600, 60, 6),
    "省頻寬": (1280, 50, 4),
}


def auto_bcast(n):
    """「自動」模式：10 台以內標準，超過 20 台省頻寬，中間折衷"""
    if n <= 10:
        return "標準", BCAST_PRESETS["標準"]
    if n <= 20:
        return "折衷", (1440, 55, 5)
    return "省頻寬", BCAST_PRESETS["省頻寬"]


IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")
# 介面字型：各系統內建的繁體中文字型
UI_FONT = "PingFang TC" if IS_MAC else ("Microsoft JhengHei" if IS_WIN else "Noto Sans CJK TC")


def mac_screen_permission(request=True):
    """macOS：檢查（必要時請求）「螢幕錄製」權限。沒權限時截圖只會拍到桌布。其他系統一律 True"""
    if not IS_MAC:
        return True
    try:
        import ctypes
        cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
        if cg.CGPreflightScreenCaptureAccess():
            return True
        if request:
            cg.CGRequestScreenCaptureAccess.restype = ctypes.c_bool
            cg.CGRequestScreenCaptureAccess()     # 跳出系統的權限詢問
        return False
    except Exception:
        return True                               # 舊版 macOS 沒有這個 API，就當作有權限


def enable_dpi_awareness():
    """Windows 高解析度螢幕縮放修正，避免截圖或全螢幕大小算錯"""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def send_msg(sock, mtype, payload=b""):
    sock.sendall(struct.pack("!BI", mtype, len(payload)) + payload)


def _recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("連線中斷")
        buf += chunk
    return bytes(buf)


def recv_msg(sock):
    mtype, length = struct.unpack("!BI", _recv_exact(sock, 5))
    payload = _recv_exact(sock, length) if length else b""
    return mtype, payload


def grab_jpeg(sct, max_width, quality):
    """擷取主螢幕，縮小後壓成 JPEG。sct 為 mss.mss() 物件（每個執行緒各自建立）"""
    mon = sct.monitors[1]
    shot = sct.grab(mon)
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    if img.width > max_width:
        h = int(img.height * max_width / img.width)
        img = img.resize((max_width, h), Image.BILINEAR)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality)
    return out.getvalue()


def local_ips():
    """本機所有區網 IP（排除 127.x 與 169.254.x 這種沒拿到位址的）"""
    ips = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))   # 不會真的送出封包，只是讓系統選出對外用的網卡
        ips.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    try:
        ips += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    out = []
    for ip in ips:
        if ip not in out and not ip.startswith(("127.", "169.254.", "0.")):
            out.append(ip)
    return out


def local_ip():
    """取得本機在區域網路的 IP（顯示用；沒有網路時回傳 127.0.0.1）"""
    ips = local_ips()
    return ips[0] if ips else "127.0.0.1"


# ---------- 學生端自動找教師端 ----------
def listen_beacon(timeout):
    """方法 1：等教師端的廣播信標，收到就回傳 IP"""
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        u.bind(("", UDP_PORT))
        deadline = time.time() + timeout
        while time.time() < deadline:
            u.settimeout(max(0.1, deadline - time.time()))
            try:
                data, addr = u.recvfrom(64)
                if data == BEACON:
                    return addr[0]
            except socket.timeout:
                break
    except OSError:
        pass
    finally:
        u.close()
    return None


def probe(ip, timeout=0.6):
    """問某個 IP「你是教師端嗎？」，是就回傳 True（教師端不會把探詢當成學生）"""
    s = None
    try:
        s = socket.create_connection((ip, TCP_PORT), timeout=timeout)
        s.settimeout(timeout)
        send_msg(s, T_PROBE)
        mtype, payload = recv_msg(s)
        return mtype == T_PROBE and payload == BEACON
    except (OSError, ConnectionError, struct.error):
        return False
    finally:
        if s:
            s.close()


def subnet_hosts(ips, max_subnets=4):
    """本機所在的每個 x.x.x.0/24 網段的 1～254 號，本機 IP 排最前面（老師和學生在同一台測試時用得到）"""
    hosts, seen = [], set()
    for ip in ips[:max_subnets]:
        a = ip.split(".")
        if len(a) != 4:
            continue
        prefix = ".".join(a[:3])
        if prefix in seen:
            continue
        seen.add(prefix)
        hosts.append(ip)
        hosts += [f"{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" != ip]
    return hosts


def scan_subnets(ips, workers=64, timeout=0.6):
    """方法 3：同時探詢同網段每個位址，第一個回應的就是教師端（一個網段約 2～3 秒）"""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    hosts = subnet_hosts(ips)
    if not hosts:
        return None
    ex = ThreadPoolExecutor(max_workers=workers)
    try:
        futs = {ex.submit(probe, h, timeout): h for h in hosts}
        for f in as_completed(futs):
            if f.result():
                return futs[f]
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    return None


# ---------- 訊息與網址 ----------
_URL_RE = re.compile(r"(https?://[^\s<>\"'，。、；！？）」』】]+|www\.[^\s<>\"'，。、；！？）」』】]+)", re.I)
MAX_URLS = 5


def find_urls(text):
    """找出訊息裡的網址（http/https，或 www. 開頭的補成 https://），去掉結尾標點、去重，最多 5 個"""
    out = []
    for m in _URL_RE.finditer(text or ""):
        u = m.group(0).rstrip(".,;:!?)]}'\"")
        if u.lower().startswith("www."):
            u = "https://" + u
        if len(u) > 10 and u not in out:
            out.append(u)
    return out[:MAX_URLS]


def url_spans(text):
    """訊息裡每段網址在文字中的位置（給學生端標成可點擊的連結）"""
    spans = []
    for m in _URL_RE.finditer(text or ""):
        raw = m.group(0)
        trimmed = raw.rstrip(".,;:!?)]}'\"")
        u = "https://" + trimmed if trimmed.lower().startswith("www.") else trimmed
        spans.append((m.start(), m.start() + len(trimmed), u))
    return spans


def pack_msg(text, open_urls=False):
    return json.dumps({"text": text, "open": bool(open_urls)}, ensure_ascii=False).encode("utf-8")


def unpack_msg(payload):
    """回傳 (文字, 是否自動開網址)；也相容舊版純文字訊息"""
    s = payload.decode("utf-8", "replace")
    if s.startswith("{"):
        try:
            d = json.loads(s)
            if isinstance(d, dict) and "text" in d:
                return str(d["text"]), bool(d.get("open"))
        except ValueError:
            pass
    return s, False
