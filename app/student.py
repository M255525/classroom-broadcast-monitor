"""學生端：定時把畫面傳給教師端，並接收老師的廣播畫面與訊息
右下角狀態列按右鍵：關於、使用警語、結束學生端

用法：
    python student.py                     自動在區網尋找教師端
    python student.py --teacher 192.168.1.10   直接指定教師端 IP
    python student.py --name 第2台         自訂顯示名稱
"""
import argparse
import io
import json
import queue
import socket
import threading
import time
import tkinter as tk

import mss
from PIL import Image, ImageTk

import ui_common
from common import (VERSION, BEACON, TCP_PORT, UDP_PORT, T_BCAST_FRAME, T_BCAST_START,
                    T_BCAST_STOP, T_CONFIG, T_HELLO, T_MSG, T_SHUTDOWN, T_THUMB, enable_dpi_awareness,
                    grab_jpeg, listen_beacon, local_ips, probe, recv_msg,
                    scan_subnets, send_msg)

# 傳給老師的畫面：預設值，連上後由教師端依人數自動調整（T_CONFIG）
DEFAULT_THUMB = {"interval": 1.0, "width": 1024, "quality": 50}
ALLOW_ESC = True       # 廣播時學生可否按 Esc 暫時關閉全螢幕
SHUTDOWN_DELAY = 3     # 老師關閉教師端後，學生端幾秒後跟著關閉（網路斷線不會關，會自動重連）


class StudentApp:
    def __init__(self, root, teacher_ip, name):
        self.root = root
        self.teacher_ip = teacher_ip
        self.name = name
        self.ui_q = queue.Queue()
        self.latest_frame = None          # 最新一張廣播畫面（已縮放好的 PIL 圖）
        self.frame_lock = threading.Lock()
        self.broadcasting = False
        self.thumb_cfg = dict(DEFAULT_THUMB)
        self.cfg_changed = threading.Event()
        self.sw, self.sh = root.winfo_screenwidth(), root.winfo_screenheight()

        # 右下角小狀態窗：讓使用者清楚知道畫面正被分享
        root.title("學生端")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        self.status = tk.Label(root, text="🔍 搜尋教師端中…", bg="#333", fg="white",
                               font=("Microsoft JhengHei", 9), padx=10, pady=4)
        self.status.pack()
        root.update_idletasks()
        root.geometry(f"+{self.sw - 330}+{self.sh - 80}")
        menu = tk.Menu(root, tearoff=0)
        menu.add_command(label=f"關於（v{VERSION}）", command=lambda: ui_common.show_about(root))
        menu.add_command(label="⚠ 使用警語", command=lambda: ui_common.show_warning(root))
        menu.add_separator()
        menu.add_command(label="結束學生端（停止分享畫面）", command=root.destroy)
        self.status.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        ui_common.first_run_warning(root, "student")

        # 廣播用全螢幕視窗
        self.bwin = tk.Toplevel(root)
        self.bwin.withdraw()
        self.bwin.overrideredirect(True)
        self.bwin.configure(bg="black")
        self.blabel = tk.Label(self.bwin, bg="black")
        self.blabel.pack(fill="both", expand=True)
        if ALLOW_ESC:
            self.bwin.bind("<Escape>", lambda e: self.bwin.withdraw())

        threading.Thread(target=self.net_loop, daemon=True).start()
        self.poll()

    # ---------- 網路 ----------
    def find_teacher(self):
        """三段式自動尋找：等廣播 → 試上次的教師端 → 掃描同網段"""
        if self.teacher_ip:
            return self.teacher_ip
        self.ui_q.put(("status", "🔍 搜尋教師端中…（1/3 等待廣播）", "#333"))
        ip = listen_beacon(4)
        if ip:
            return ip
        last = ui_common.load_cfg().get("lastTeacher")
        if last:
            self.ui_q.put(("status", f"🔍 搜尋教師端中…（2/3 試上次的 {last}）", "#333"))
            if probe(last, 1.0):
                return last
        ips = local_ips()
        if ips:
            nets = "、".join(sorted({".".join(x.split(".")[:3]) + ".x" for x in ips[:4]}))
            self.ui_q.put(("status", f"🔍 搜尋教師端中…（3/3 掃描 {nets}）", "#333"))
            ip = scan_subnets(ips)
            if ip:
                return ip
        return None

    def net_loop(self):
        while True:
            ip = self.find_teacher()
            if not ip:
                self.ui_q.put(("status", "✖ 找不到教師端，重試中…（請確認教師端已開啟）", "#b71c1c"))
                time.sleep(3)
                continue
            stop = threading.Event()
            sock = None
            try:
                sock = socket.create_connection((ip, TCP_PORT), timeout=5)
                sock.settimeout(None)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                send_msg(sock, T_HELLO, json.dumps({"name": self.name}).encode("utf-8"))
                self.ui_q.put(("status", f"● 已連線教師端 {ip}｜畫面分享中", "#1b5e20"))
                cfg = ui_common.load_cfg()
                if cfg.get("lastTeacher") != ip:      # 記住，下次直接連
                    cfg["lastTeacher"] = ip
                    ui_common.save_cfg(cfg)
                threading.Thread(target=self.thumb_loop, args=(sock, stop), daemon=True).start()
                while True:
                    mtype, payload = recv_msg(sock)
                    if mtype == T_BCAST_START:
                        self.ui_q.put(("bcast", True))
                    elif mtype == T_BCAST_STOP:
                        self.ui_q.put(("bcast", False))
                    elif mtype == T_BCAST_FRAME:
                        self._store_frame(payload)
                    elif mtype == T_CONFIG:
                        self._apply_config(payload)
                    elif mtype == T_MSG:
                        self.ui_q.put(("msg", payload.decode("utf-8", "replace")))
                    elif mtype == T_SHUTDOWN:      # 老師關閉教師端＝下課：停止分享並關閉學生端
                        stop.set()
                        sock.close()
                        self.ui_q.put(("shutdown",))
                        return
            except (OSError, ConnectionError):
                pass
            stop.set()
            self.thumb_cfg = dict(DEFAULT_THUMB)
            if sock:
                sock.close()
            self.ui_q.put(("bcast", False))
            self.ui_q.put(("status", "✖ 與教師端中斷，重新連線中…", "#b71c1c"))
            time.sleep(2)

    def _apply_config(self, payload):
        """教師端依人數調整：只接受合理範圍內的數值"""
        try:
            cfg = json.loads(payload.decode("utf-8"))
            self.thumb_cfg = {
                "interval": min(10.0, max(0.3, float(cfg.get("interval", 1.0)))),
                "width": min(1920, max(240, int(cfg.get("width", 1024)))),
                "quality": min(90, max(20, int(cfg.get("quality", 50)))),
            }
            self.cfg_changed.set()
        except (ValueError, TypeError, AttributeError):
            pass

    def thumb_loop(self, sock, stop):
        try:
            with mss.mss() as sct:
                while not stop.is_set():
                    cfg = self.thumb_cfg
                    send_msg(sock, T_THUMB, grab_jpeg(sct, cfg["width"], cfg["quality"]))
                    self.cfg_changed.clear()
                    # 等下一次；若老師改了設定（例如點開放大）就提早傳
                    t_end = time.time() + cfg["interval"]
                    while not stop.is_set() and time.time() < t_end and not self.cfg_changed.is_set():
                        stop.wait(0.1)
        except OSError:
            pass

    def _store_frame(self, jpg):
        img = Image.open(io.BytesIO(jpg)).convert("RGB")
        img.thumbnail((self.sw, self.sh))   # 等比縮放到符合螢幕
        with self.frame_lock:
            self.latest_frame = img

    # ---------- 畫面（只在主執行緒操作 Tk） ----------
    def poll(self):
        while not self.ui_q.empty():
            item = self.ui_q.get()
            if item[0] == "status":
                self.status.config(text=item[1], bg=item[2])
            elif item[0] == "bcast":
                self.set_broadcast(item[1])
            elif item[0] == "msg":
                self.show_message(item[1])
            elif item[0] == "shutdown":
                self.set_broadcast(False)
                self.status.config(text=f"■ 教師端已結束，學生端 {SHUTDOWN_DELAY} 秒後關閉", bg="#455a64")
                self.root.after(SHUTDOWN_DELAY * 1000, self.root.destroy)
        if self.broadcasting:
            with self.frame_lock:
                img, self.latest_frame = self.latest_frame, None
            if img is not None:
                photo = ImageTk.PhotoImage(img)
                self.blabel.config(image=photo)
                self.blabel.image = photo
        self.root.after(30, self.poll)

    def set_broadcast(self, on):
        self.broadcasting = on
        if on:
            self.bwin.geometry(f"{self.sw}x{self.sh}+0+0")
            self.bwin.deiconify()
            self.bwin.attributes("-topmost", True)
            self.bwin.focus_force()
        else:
            self.bwin.withdraw()
            self.blabel.config(image="")
            self.blabel.image = None

    def show_message(self, text):
        top = tk.Toplevel(self.root)
        top.title("老師的訊息")
        top.attributes("-topmost", True)
        tk.Label(top, text=text, font=("Microsoft JhengHei", 16), padx=30, pady=20,
                 wraplength=600).pack()
        tk.Button(top, text="知道了", width=10, command=top.destroy).pack(pady=(0, 15))
        top.update_idletasks()
        x = (self.sw - top.winfo_width()) // 2
        y = (self.sh - top.winfo_height()) // 3
        top.geometry(f"+{x}+{y}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", help="教師端 IP（通常不用填：會自動等廣播、試上次的教師端、掃描同網段）")
    ap.add_argument("--name", default=socket.gethostname(), help="顯示在老師畫面上的名稱")
    args = ap.parse_args()
    enable_dpi_awareness()
    root = tk.Tk()
    StudentApp(root, args.teacher, args.name)
    root.mainloop()
