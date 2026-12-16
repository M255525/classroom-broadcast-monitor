"""桌面程式共用：版本、設定檔、首次警語、關於視窗"""
import json
import os
import tkinter as tk
import webbrowser

from common import APP_NAME, IS_MAC, UI_FONT, VERSION, mac_screen_permission

SITE_URL = "https://m255525.github.io/classroom-broadcast-monitor/"
MANUAL_URL = SITE_URL + "manual.html"
REPO_URL = "https://github.com/M255525/classroom-broadcast-monitor"
FONT = (UI_FONT, 10)

WARNING_TEXT = """\
1. 本程式會把學生電腦的畫面傳給教師端。請只用在你有權管理的電腦（例如自己的教室、公司訓練教室），並在使用前清楚告知使用者「畫面會被老師看到」。未經同意監看他人電腦，可能違反個人資料保護法或其他法規。

2. 畫面以「未加密」方式在區域網路內傳送，只適合在信任的內部網路使用，不要在公共 Wi-Fi 或跨網際網路使用。

3. 學生端右下角會一直顯示「畫面分享中」，請勿修改程式把它隱藏，用來暗中監看。

4. 本程式以 MIT 授權免費提供，「現況提供、不負任何保證」；因使用造成的任何損失，作者不負責任。

5. 本程式為非官方工具，與 Microsoft Windows、Apple macOS、Python、GitHub 等無隸屬或合作關係，這些名稱為其所有者的商標。"""


def _cfg_path():
    if os.environ.get("APPDATA"):                         # Windows（測試時也用它指定暫存資料夾）
        base = os.environ["APPDATA"]
    elif IS_MAC:
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.path.expanduser("~/.config")
    folder = os.path.join(base, "ClassroomBroadcastMonitor")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")


def load_cfg():
    try:
        with open(_cfg_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_cfg(cfg):
    try:
        with open(_cfg_path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def _dialog(root, title, body, buttons):
    top = tk.Toplevel(root)
    top.title(title)
    top.attributes("-topmost", True)
    top.resizable(False, False)
    txt = tk.Text(top, width=58, height=min(22, body.count("\n") + 6), wrap="word",
                  font=FONT, padx=14, pady=10, relief="flat", bg=top.cget("bg"))
    txt.insert("1.0", body)
    txt.config(state="disabled")
    txt.pack()
    row = tk.Frame(top, pady=8)
    row.pack()
    for label, cmd in buttons:
        tk.Button(row, text=label, width=12,
                  command=(lambda c=cmd: (c and c(), top.destroy()))).pack(side="left", padx=4)
    top.update_idletasks()
    x = (top.winfo_screenwidth() - top.winfo_width()) // 2
    y = (top.winfo_screenheight() - top.winfo_height()) // 3
    top.geometry(f"+{x}+{y}")
    return top


def show_warning(root):
    return _dialog(root, "⚠ 使用警語", WARNING_TEXT, [("我知道了", None)])


def first_run_warning(root, role):
    """第一次開啟自動跳出警語（教師端、學生端分開記錄）"""
    cfg = load_cfg()
    key = f"warnSeen_{role}"
    if not cfg.get(key):
        cfg[key] = VERSION
        save_cfg(cfg)
        root.after(300, lambda: show_warning(root))


MAC_PERMISSION_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"


def check_mac_permission(root, role):
    """Mac：沒有「螢幕錄製」權限時說明怎麼開（學生端一開就檢查；教師端開始廣播時檢查）"""
    if mac_screen_permission(request=True):
        return True
    who = "老師才看得到你的畫面" if role == "student" else "才能把你的畫面廣播給學生"
    body = (f"macOS 需要你允許「螢幕錄製」，{who}。\n\n"
            "1. 按下面的「開啟系統設定」\n"
            "2. 在「螢幕與系統錄音」（或「螢幕錄製」）清單裡，打開本程式的開關\n"
            "3. 系統會要求「結束並重新打開」，照做即可\n\n"
            "沒有開啟的話，畫面只會拍到桌布。")
    import subprocess
    _dialog(root, "需要螢幕錄製權限", body, [
        ("開啟系統設定", lambda: subprocess.Popen(["open", MAC_PERMISSION_URL])),
        ("稍後", None),
    ])
    return False


def show_about(root):
    body = (f"{APP_NAME}  v{VERSION}\n\n"
            "在同一個區域網路裡：老師可以同時監看所有學生電腦的畫面，"
            "也可以把自己的畫面全螢幕廣播給學生。\n\n"
            "創作者：Mark Tsai（蔡豐全）\n"
            "聯絡信箱：tsaimark@gmail.com\n\n"
            f"官網與下載：{SITE_URL}\n"
            f"原始碼：{REPO_URL}\n"
            "授權：MIT（免費使用、可修改，作者不負任何保證責任）")
    return _dialog(root, "關於本程式", body, [
        ("📖 操作手冊", lambda: webbrowser.open(MANUAL_URL)),
        ("⚠ 使用警語", lambda: show_warning(root)),
        ("關閉", None),
    ])


# ---------- 跑馬燈（工作區共用公告，和網頁工具同一個來源；不可關、滑鼠移入暫停） ----------
MARQUEE_URL = ("https://script.google.com/macros/s/AKfycbwKX0DNNbY8y4nf90BFTHtxgfqJcHHcZasRrgycl4QAe52_"
               "hkjMWSkYk4xOsqU-JPCROw/exec")
MARQUEE_SPEED = 90                 # 每秒移動幾像素（和網頁版一致）
MARQUEE_REFRESH_MS = 20 * 60 * 1000
_LINK_RE = None


def parse_marquee(items):
    """把公告轉成顯示文字；[文字](網址) 只顯示文字，網址留著給點擊用"""
    import re
    global _LINK_RE
    _LINK_RE = _LINK_RE or re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
    texts, links = [], []
    for it in items:
        s = str(it).strip()
        if not s:
            continue
        links += [m.group(2) for m in _LINK_RE.finditer(s)]
        texts.append(_LINK_RE.sub(r"\1", s))
    return "　★　".join(texts), links


def fetch_marquee(timeout=8):
    """向公告服務要最新公告；教室沒網路就回傳 None（改用上次存的）"""
    import urllib.request
    try:
        req = urllib.request.Request(MARQUEE_URL, data=json.dumps({"serial": ""}).encode("utf-8"),
                                     headers={"Content-Type": "text/plain;charset=utf-8"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        items = d.get("marquee") if isinstance(d, dict) else None
        if isinstance(items, list) and items:
            return [str(x) for x in items][:20]
    except Exception:
        pass
    return None


class MarqueeBar(tk.Frame):
    """視窗最上方的公告跑馬燈：沒有公告就不顯示"""

    def __init__(self, root, before=None, fetch=None):
        super().__init__(root, bg="#1B2A4A", height=30)
        self.root, self.before = root, before
        self.fetch = fetch or (lambda: fetch_marquee())
        self.canvas = tk.Canvas(self, height=30, bg="#1B2A4A", highlightthickness=0, cursor="hand2")
        self.canvas.pack(fill="x")
        self.text_id = None
        self.links = []
        self.paused = False
        self.shown = False
        self._last = None
        self._pending = None
        self.canvas.bind("<Enter>", lambda e: setattr(self, "paused", True))
        self.canvas.bind("<Leave>", lambda e: setattr(self, "paused", False))
        self.canvas.bind("<Button-1>", self._click)
        cached = load_cfg().get("marquee") or []
        if cached:
            self.set_items(cached)
        self._refresh()
        self._tick()

    def set_items(self, items):
        text, links = parse_marquee(items)
        self.links = links
        if not text:
            return
        if self.text_id is None:
            x = max(self.canvas.winfo_width(), 600)
            self.text_id = self.canvas.create_text(x, 15, text=text, anchor="w", fill="#F8F6F0",
                                                   font=(UI_FONT, 10, "bold"))
        else:
            self.canvas.itemconfig(self.text_id, text=text)
        if not self.shown:
            kw = {"before": self.before} if self.before else {}
            self.pack(fill="x", side="top", **kw)
            self.shown = True

    def _refresh(self):
        import threading

        def work():                      # 背景抓公告；結果交給主執行緒的 _tick 套用（Tk 不能跨執行緒操作）
            items = self.fetch()
            if items:
                self._pending = items
        threading.Thread(target=work, daemon=True).start()
        self.root.after(MARQUEE_REFRESH_MS, self._refresh)

    def _apply(self, items):
        cfg = load_cfg()
        if cfg.get("marquee") != items:
            cfg["marquee"] = items
            save_cfg(cfg)
        self.set_items(items)

    def _tick(self):
        import time
        if self._pending is not None:
            items, self._pending = self._pending, None
            self._apply(items)
        now = time.time()
        dt = now - (self._last or now)
        self._last = now
        if self.text_id is not None and not self.paused:
            self.canvas.move(self.text_id, -MARQUEE_SPEED * min(dt, 0.2), 0)
            x1, _, x2, _ = self.canvas.bbox(self.text_id)
            if x2 < 0:                                   # 整段跑完，從右邊重新進場
                self.canvas.move(self.text_id, self.canvas.winfo_width() - x1 + 20, 0)
        self.root.after(30, self._tick)

    def _click(self, e):
        if self.links:
            webbrowser.open(self.links[0])
