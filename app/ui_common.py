"""桌面程式共用：版本、設定檔、首次警語、關於視窗"""
import json
import os
import tkinter as tk
import webbrowser

from common import APP_NAME, VERSION

SITE_URL = "https://m255525.github.io/classroom-broadcast-monitor/"
MANUAL_URL = SITE_URL + "manual.html"
REPO_URL = "https://github.com/M255525/classroom-broadcast-monitor"
FONT = ("Microsoft JhengHei", 10)

WARNING_TEXT = """\
1. 本程式會把學生電腦的畫面傳給教師端。請只用在你有權管理的電腦（例如自己的教室、公司訓練教室），並在使用前清楚告知使用者「畫面會被老師看到」。未經同意監看他人電腦，可能違反個人資料保護法或其他法規。

2. 畫面以「未加密」方式在區域網路內傳送，只適合在信任的內部網路使用，不要在公共 Wi-Fi 或跨網際網路使用。

3. 學生端右下角會一直顯示「畫面分享中」，請勿修改程式把它隱藏，用來暗中監看。

4. 本程式以 MIT 授權免費提供，「現況提供、不負任何保證」；因使用造成的任何損失，作者不負責任。

5. 本程式為非官方工具，與 Microsoft Windows、Python、GitHub 等無隸屬或合作關係，這些名稱為其所有者的商標。"""


def _cfg_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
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
