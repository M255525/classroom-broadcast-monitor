"""教師端：監看學生畫面 + 廣播自己的畫面給所有學生（20～40 台教室版）"""
import io
import json
import queue
import re
import socket
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import ttk

import mss
from PIL import Image, ImageTk

import ui_common
from common import (APP_NAME, IS_MAC, UI_FONT, VERSION, BEACON, TCP_PORT, UDP_PORT, BCAST_PRESETS,
                    FOCUS_PROFILE, T_BCAST_FRAME, T_BCAST_START, T_BCAST_STOP,
                    T_CONFIG, T_HELLO, T_MSG, T_PROBE, T_SHUTDOWN, T_THUMB, auto_bcast,
                    enable_dpi_awareness, grab_jpeg, local_ip, local_ips, recv_msg,
                    find_urls, pack_msg, send_msg, thumb_profile)

TILE_SIZES = {"大": 420, "中": 300, "小": 200}
STALE_SEC = 6          # 超過幾秒沒新畫面就標「無回應」
DROP_SEC = 30          # 超過幾秒完全沒收到資料就當作離線移除


def auto_tile_width(n):
    """依人數決定每格寬度（「自動」模式）"""
    if n <= 4:
        return 420
    if n <= 9:
        return 340
    if n <= 16:
        return 280
    if n <= 30:
        return 220
    return 190


def columns_for(avail_width, tile_w):
    return max(1, (avail_width - 8) // (tile_w + 12))


def natural_key(s):
    """讓「第2台」排在「第10台」前面"""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


class Client:
    """代表一台已連線的學生電腦"""

    def __init__(self, sock, addr):
        self.sock = sock
        self.addr = addr
        self.name = addr[0]
        self.jpeg = None
        self.seq = 0              # 每收到一張新畫面 +1，畫面沒變就不重新解碼
        self.alive = True
        self.last_seen = time.time()
        self.cfg_sent = None
        self._ctrl = queue.Queue()
        self._frame = None
        self._ev = threading.Event()

    # 每台學生各自一條送出執行緒，慢的電腦只會掉格，不會拖累其他台
    def push_ctrl(self, mtype, payload=b""):
        self._ctrl.put((mtype, payload))
        self._ev.set()

    def push_frame(self, jpg):
        self._frame = jpg   # 只保留最新一張，舊的直接丟掉
        self._ev.set()

    def sender_loop(self):
        try:
            while self.alive:
                self._ev.wait(1)
                self._ev.clear()
                while not self._ctrl.empty():
                    send_msg(self.sock, *self._ctrl.get())
                f, self._frame = self._frame, None
                if f:
                    send_msg(self.sock, T_BCAST_FRAME, f)
        except OSError:
            pass
        self.close()

    def close(self):
        self.alive = False
        try:
            self.sock.close()
        except OSError:
            pass


class TeacherServer:
    def __init__(self):
        self.clients = {}
        self.lock = threading.Lock()
        self.broadcasting = False
        self.bcast_mode = "自動"
        self.focus = set()          # 老師正在放大看的學生
        self.bytes_out = 0          # 廣播送出的位元組（算即時流量用）
        self.closing = False

    def start(self):
        for fn in (self._accept_loop, self._beacon_loop, self._broadcast_loop):
            threading.Thread(target=fn, daemon=True).start()

    def client_list(self):
        with self.lock:
            return [c for c in self.clients.values() if c.alive]

    def bcast_params(self):
        n = len(self.client_list())
        if self.bcast_mode == "自動":
            label, p = auto_bcast(n)
            return f"自動（{label}）", p
        return self.bcast_mode, BCAST_PRESETS[self.bcast_mode]

    def apply_profiles(self):
        """依人數與放大檢視，通知每台學生該用多快、多大的畫面"""
        clients = self.client_list()
        base = thumb_profile(len(clients))
        for c in clients:
            cfg = FOCUS_PROFILE if c.addr in self.focus else base
            if cfg != c.cfg_sent:
                c.cfg_sent = cfg
                c.push_ctrl(T_CONFIG, json.dumps(cfg).encode("utf-8"))
        return base

    def _accept_loop(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", TCP_PORT))
        srv.listen(128)
        while True:
            sock, addr = srv.accept()
            if self.closing:              # 正在關閉：不再接受新連線
                sock.close()
                continue
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            sock.settimeout(DROP_SEC)   # 學生電腦直接斷電時，最多等這麼久就移除
            c = Client(sock, addr)
            threading.Thread(target=self._recv_loop, args=(c,), daemon=True).start()

    def _register(self, c):
        """收到 HELLO 才算正式的學生（探詢連線不會出現在監看牆）"""
        with self.lock:
            self.clients[c.addr] = c
        threading.Thread(target=c.sender_loop, daemon=True).start()
        if self.broadcasting:          # 廣播中才連進來的也要收到
            c.push_ctrl(T_BCAST_START)
        self.apply_profiles()

    def _recv_loop(self, c):
        try:
            mtype, payload = recv_msg(c.sock)
            if mtype == T_PROBE:           # 學生端在掃描找教師端：回答「我是」後關閉
                send_msg(c.sock, T_PROBE, BEACON)
                c.close()
                return
            if mtype != T_HELLO:
                c.close()
                return
            c.name = json.loads(payload.decode("utf-8")).get("name", c.name)
            c.last_seen = time.time()
            self._register(c)
            while c.alive:
                mtype, payload = recv_msg(c.sock)
                if mtype == T_HELLO:
                    c.name = json.loads(payload.decode("utf-8")).get("name", c.name)
                elif mtype == T_THUMB:
                    c.jpeg = payload
                    c.seq += 1
                    c.last_seen = time.time()
        except (OSError, ConnectionError, ValueError):   # socket.timeout 也是 OSError
            pass
        c.close()
        with self.lock:
            self.clients.pop(c.addr, None)
        self.focus.discard(c.addr)
        self.apply_profiles()

    def _beacon_loop(self):
        """每 2 秒在區網喊一次「我是教師端」，學生端就能自動找到"""
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        while True:
            try:
                u.sendto(BEACON, ("255.255.255.255", UDP_PORT))
            except OSError:
                pass
            time.sleep(2)

    def _broadcast_loop(self):
        with mss.mss() as sct:
            while True:
                if not self.broadcasting:
                    time.sleep(0.1)
                    continue
                t0 = time.time()
                _, (width, quality, fps) = self.bcast_params()
                jpg = grab_jpeg(sct, width, quality)
                if self.broadcasting:
                    clients = self.client_list()
                    for c in clients:
                        c.push_frame(jpg)
                    self.bytes_out += len(jpg) * len(clients)
                time.sleep(max(0, 1 / fps - (time.time() - t0)))

    def set_broadcast(self, on):
        self.broadcasting = on
        for c in self.client_list():
            c.push_ctrl(T_BCAST_START if on else T_BCAST_STOP)

    def shutdown(self, wait=1.5):
        """老師關閉教師端：通知每台學生端開始 5 分鐘倒數，最多等 wait 秒讓通知送出"""
        self.closing = True
        clients = self.client_list()
        for c in clients:
            c._frame = None                 # 不再送廣播畫面，讓通知先到
            c.push_ctrl(T_SHUTDOWN)
        deadline = time.time() + wait
        while time.time() < deadline and any(c.alive and not c._ctrl.empty() for c in clients):
            time.sleep(0.05)
        time.sleep(0.2)
        return len(clients)

    def send_text(self, text, open_urls=False):
        payload = pack_msg(text, open_urls)
        for c in self.client_list():
            c.push_ctrl(T_MSG, payload)


class TeacherApp:
    def __init__(self, root, server=None):
        self.root = root
        self.server = server or TeacherServer()
        if server is None:
            self.server.start()
        self.tiles = {}        # addr -> dict(frame, img, name, seq)
        self.order = []
        self.layout_key = None
        self.viewers = {}      # addr -> (toplevel, label, seq)
        self.float_bar = None
        self._rate_t, self._rate_b, self.mbps = time.time(), 0, 0.0

        root.title(f"{APP_NAME} v{VERSION}｜教師端  本機 IP：{local_ip()}")
        root.geometry("1340x760")
        root.minsize(720, 420)

        bar = tk.Frame(root, padx=8, pady=6)
        bar.pack(fill="x")
        self.marquee = ui_common.MarqueeBar(root, before=bar)   # 工作區公告跑馬燈（有公告才出現）
        self.btn_bcast = tk.Button(bar, text="▶ 開始廣播我的畫面", width=18,
                                   command=self.toggle_broadcast, bg="#2e7d32", fg="white")
        self.btn_bcast.pack(side="left")
        tk.Button(bar, text="✉ 傳送訊息", command=self.ask_message).pack(side="left", padx=6)
        tk.Label(bar, text="廣播畫質").pack(side="left", padx=(10, 2))
        self.cb_quality = ttk.Combobox(bar, values=["自動", "清晰", "標準", "省頻寬"],
                                       width=7, state="readonly")
        self.cb_quality.set("自動")
        self.cb_quality.bind("<<ComboboxSelected>>",
                             lambda e: setattr(self.server, "bcast_mode", self.cb_quality.get()))
        self.cb_quality.pack(side="left")
        tk.Label(bar, text="格子").pack(side="left", padx=(10, 2))
        self.cb_tile = ttk.Combobox(bar, values=["自動", "大", "中", "小"], width=5, state="readonly")
        self.cb_tile.set("自動")
        self.cb_tile.bind("<<ComboboxSelected>>", lambda e: self.refresh(force=True))
        self.cb_tile.pack(side="left")
        tk.Button(bar, text="ℹ 關於", command=lambda: ui_common.show_about(root)).pack(side="right")
        tk.Button(bar, text="⚠ 警語", command=lambda: ui_common.show_warning(root)).pack(side="right", padx=4)
        tk.Button(bar, text="📖 手冊", command=lambda: webbrowser.open(ui_common.MANUAL_URL)).pack(side="right")

        info = tk.Frame(root)
        info.pack(fill="x")
        self.ips = local_ips() or ["127.0.0.1"]
        tk.Label(info, text="本機 IP：" + "、".join(self.ips), padx=10,
                 font=(UI_FONT, 10, "bold"), fg="#1B2A4A").pack(side="left")
        tk.Button(info, text="📋 複製 IP", command=self.copy_ip, pady=0).pack(side="left")
        self.status = tk.Label(info, anchor="w", padx=10, fg="#444", font=(UI_FONT, 9))
        self.status.pack(side="left", fill="x")

        # 可捲動的監看牆
        wrap = tk.Frame(root)
        wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(wrap, highlightthickness=0, bg="#eceff4")
        sb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.grid = tk.Frame(self.canvas, bg="#eceff4", padx=4, pady=4)
        self.canvas.create_window((0, 0), window=self.grid, anchor="nw")
        self.grid.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.refresh(force=False, schedule=False))
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)          # Windows
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))  # Linux
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))
        self.empty = tk.Label(self.grid, text="等待學生連線…\n請在學生電腦開啟學生端",
                              bg="#eceff4", fg="#777", font=(UI_FONT, 14), pady=60)

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        ui_common.first_run_warning(root, "teacher")
        self.refresh()

    def on_close(self):
        """關閉教師端＝下課：學生端收到通知，5 分鐘後自動關閉（期間重新開啟教師端就取消）"""
        self.status.config(text="正在通知學生端關閉…")
        self.root.update_idletasks()
        self.server.shutdown()
        self.root.destroy()

    def copy_ip(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.ips[0])
        self.status.config(text=f"已複製 {self.ips[0]}（學生端通常會自動找到，不用輸入）")

    def _on_wheel(self, e):
        if isinstance(e.widget, str) or e.widget.winfo_toplevel() is not self.root:
            return
        step = -e.delta if IS_MAC else int(-e.delta / 120) * 3     # Mac 的滾輪數值小很多
        self.canvas.yview_scroll(step, "units")

    # ---------- 廣播 ----------
    def toggle_broadcast(self):
        on = not self.server.broadcasting
        if on and IS_MAC:
            ui_common.check_mac_permission(self.root, "teacher")   # 沒權限只拍得到桌布，先提醒
        self.server.set_broadcast(on)
        if on:
            self.btn_bcast.config(text="■ 停止廣播", bg="#c62828")
            self.root.iconify()        # 縮小教師視窗，避免被廣播出去
            self._show_float_bar()
        else:
            self.btn_bcast.config(text="▶ 開始廣播我的畫面", bg="#2e7d32")
            if self.float_bar:
                self.float_bar.destroy()
                self.float_bar = None
            self.root.deiconify()

    def _show_float_bar(self):
        fb = tk.Toplevel(self.root)
        fb.overrideredirect(True)
        fb.attributes("-topmost", True)
        fb.geometry(f"+{self.root.winfo_screenwidth() // 2 - 110}+8")
        tk.Button(fb, text="● 廣播中｜按此停止", bg="#c62828", fg="white",
                  font=(UI_FONT, 11, "bold"), padx=12,
                  command=self.toggle_broadcast).pack()
        self.float_bar = fb

    def ask_message(self):
        """傳訊息給所有學生；訊息裡的網址在學生端可以點開，也可以勾選自動開啟"""
        top = tk.Toplevel(self.root)
        top.title("傳送訊息")
        top.transient(self.root)
        top.resizable(False, False)
        font = (UI_FONT, 11)
        tk.Label(top, text="要顯示在所有學生電腦上的訊息（可以貼網址）：", font=font, anchor="w").pack(
            fill="x", padx=14, pady=(12, 4))
        box = tk.Text(top, width=56, height=5, font=font, wrap="word")
        box.pack(padx=14)
        info = tk.Label(top, text="", fg="#1B2A4A", font=(UI_FONT, 9), anchor="w")
        info.pack(fill="x", padx=14, pady=(4, 0))
        cfg = ui_common.load_cfg()
        auto = tk.BooleanVar(value=bool(cfg.get("autoOpenUrls", False)))
        chk = tk.Checkbutton(top, text="在學生電腦自動開啟訊息裡的網址（用預設瀏覽器）", variable=auto, font=font)
        chk.pack(anchor="w", padx=10, pady=4)

        def update(_e=None):
            urls = find_urls(box.get("1.0", "end"))
            info.config(text=(f"偵測到 {len(urls)} 個網址：學生端可以點開或複製" if urls else "沒有網址：只顯示文字"))
            chk.config(state="normal" if urls else "disabled")
        box.bind("<KeyRelease>", update)
        box.bind("<<Paste>>", lambda e: top.after(10, update))

        def send():
            text = box.get("1.0", "end").strip()
            if not text:
                return
            open_urls = auto.get() and bool(find_urls(text))
            c = ui_common.load_cfg()
            c["autoOpenUrls"] = auto.get()
            ui_common.save_cfg(c)
            self.server.send_text(text, open_urls)
            n = len(self.server.client_list())
            self.status.config(text=f"已傳送訊息給 {n} 台" + ("（並自動開啟網址）" if open_urls else ""))
            top.destroy()
        row = tk.Frame(top)
        row.pack(pady=(6, 12))
        tk.Button(row, text="傳送", width=10, command=send, bg="#2e7d32", fg="white").pack(side="left", padx=4)
        tk.Button(row, text="取消", width=10, command=top.destroy).pack(side="left", padx=4)
        update()
        box.focus_set()
        self.msg_dialog = (top, box, auto, send)      # 測試用

    # ---------- 監看牆 ----------
    def tile_width(self, n):
        choice = self.cb_tile.get()
        return auto_tile_width(n) if choice == "自動" else TILE_SIZES[choice]

    def refresh(self, force=False, schedule=True):
        clients = {c.addr: c for c in self.server.client_list()}
        order = sorted(clients, key=lambda a: natural_key(clients[a].name))
        n = len(order)
        avail = max(self.canvas.winfo_width(), 300)
        tw = self.tile_width(n)
        cols = columns_for(avail, tw)
        if self.cb_tile.get() == "自動":       # 自動模式把格子撐滿視窗寬度（取 20 的倍數，拖拉視窗時不會一直重排）
            tw = max(tw, ((avail - 8) // cols - 12) // 20 * 20)
        th = tw * 9 // 16
        key = (tw, cols)

        if force or key != self.layout_key:        # 格子大小或欄數改變：整片重建
            for t in self.tiles.values():
                t["frame"].destroy()
            self.tiles = {}
            self.layout_key = key
            self.order = []
        for addr in list(self.tiles):
            if addr not in clients:
                self.tiles.pop(addr)["frame"].destroy()
        for addr in order:
            if addr not in self.tiles:
                self.tiles[addr] = self._make_tile(addr, tw, th)
        if order != self.order:
            for i, addr in enumerate(order):
                self.tiles[addr]["frame"].grid(row=i // cols, column=i % cols, padx=5, pady=5)
            self.order = order
        if n:
            self.empty.grid_forget()
        else:
            self.empty.grid(row=0, column=0)

        now = time.time()
        stale = 0
        for addr in order:
            c, t = clients[addr], self.tiles[addr]
            is_stale = now - c.last_seen > STALE_SEC
            stale += is_stale
            label = f"{c.name}" + ("  ⚠ 無回應" if is_stale else "")
            if t["name"].cget("text") != label:
                t["name"].config(text=label, fg="#c62828" if is_stale else "#222")
            if c.jpeg and c.seq != t["seq"]:      # 只有新畫面才解碼，40 台也不卡
                t["seq"] = c.seq
                photo = ImageTk.PhotoImage(self._decode(c.jpeg, tw, th))
                t["img"].config(image=photo)
                t["img"].image = photo

        self._refresh_viewers(clients)
        base = self.server.apply_profiles()
        self._update_status(n, stale, base)
        if schedule:
            self.root.after(500, self.refresh)

    @staticmethod
    def _decode(jpg, w, h):
        img = Image.open(io.BytesIO(jpg))
        img.draft("RGB", (w, h))              # JPEG 直接用低解析度解碼，快很多
        img = img.convert("RGB")
        img.thumbnail((w, h))
        if img.size != (w, h):                # 補成固定大小，格子才會整齊
            bg = Image.new("RGB", (w, h), (34, 34, 34))
            bg.paste(img, ((w - img.width) // 2, (h - img.height) // 2))
            img = bg
        return img

    def _make_tile(self, addr, tw, th):
        frame = tk.Frame(self.grid, bd=1, relief="solid", bg="white")
        blank = ImageTk.PhotoImage(Image.new("RGB", (tw, th), (34, 34, 34)))
        img = tk.Label(frame, image=blank, bd=0, cursor="hand2")
        img.image = blank
        img.pack()
        name = tk.Label(frame, font=(UI_FONT, 9 if tw < 260 else 10), bg="white",
                        anchor="w", width=1)
        name.pack(fill="x", padx=4)
        img.bind("<Button-1>", lambda e, a=addr: self.open_viewer(a))
        return {"frame": frame, "img": img, "name": name, "seq": -1}

    def open_viewer(self, addr):
        """點縮圖可放大看單一台（那台會暫時改成清楚、快速的畫面）"""
        if addr in self.viewers:
            self.viewers[addr][0].lift()
            return
        top = tk.Toplevel(self.root)
        c = next((x for x in self.server.client_list() if x.addr == addr), None)
        top.title(f"放大檢視：{c.name if c else addr[0]}（{addr[0]}）")
        top.geometry("1060x620")
        lbl = tk.Label(top, bg="black", fg="#aaa", text="切換成清楚畫面中…")
        lbl.pack(fill="both", expand=True)

        def close():
            self.viewers.pop(addr, None)
            self.server.focus.discard(addr)
            top.destroy()
        top.protocol("WM_DELETE_WINDOW", close)
        self.viewers[addr] = [top, lbl, -1]
        self.server.focus.add(addr)
        self.server.apply_profiles()

    def _refresh_viewers(self, clients):
        for addr, v in list(self.viewers.items()):
            top, lbl, seq = v
            c = clients.get(addr)
            if not c or not c.jpeg or c.seq == seq:
                continue
            v[2] = c.seq
            w, h = max(lbl.winfo_width(), 100), max(lbl.winfo_height(), 100)
            img = Image.open(io.BytesIO(c.jpeg)).convert("RGB")
            img.thumbnail((w, h))
            photo = ImageTk.PhotoImage(img)
            lbl.config(image=photo, text="")
            lbl.image = photo

    def _update_status(self, n, stale, base):
        now = time.time()
        if now - self._rate_t >= 2:
            self.mbps = (self.server.bytes_out - self._rate_b) * 8 / (now - self._rate_t) / 1e6
            self._rate_t, self._rate_b = now, self.server.bytes_out
        if not n:
            self.status.config(text="尚無學生連線")
            return
        q_label, _ = self.server.bcast_params()
        parts = [f"已連線 {n} 台" + (f"（{stale} 台無回應）" if stale else ""),
                 f"監看每 {base['interval']:g} 秒更新",
                 f"廣播畫質：{q_label}"]
        if self.server.broadcasting:
            parts.append(f"廣播流量約 {self.mbps:.0f} Mbps")
        if n > 40:
            parts.append("⚠ 超過 40 台，建議改用有線千兆網路並把廣播畫質設為「省頻寬」")
        self.status.config(text="｜".join(parts))


if __name__ == "__main__":
    enable_dpi_awareness()
    root = tk.Tk()
    TeacherApp(root)
    root.mainloop()
