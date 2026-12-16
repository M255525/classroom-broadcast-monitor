"""訊息與網址：偵測、打包、相容舊版、教師端傳送視窗、學生端可點連結／按鈕／自動開啟（Xvfb＋python3.12）"""
import os, sys, tempfile, time, socket, json
os.environ["APPDATA"] = tempfile.mkdtemp()
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(here, "..", "app"))
import common
ok = 0
def check(c, m):
    global ok
    if not c: raise AssertionError(m)
    ok += 1; print("ok", m)
F = common.find_urls
check(F("請開 https://example.com/a?x=1。謝謝") == ["https://example.com/a?x=1"], "中文句號不算進網址")
check(F("講義：www.example.com/doc，作業 http://a.tw/b") == ["https://www.example.com/doc", "http://a.tw/b"], "www 補 https、多個網址")
check(F("（https://x.org/p）") == ["https://x.org/p"], "去掉全形括號")
check(F("今天沒有網址") == [], "沒有網址")
check(F("https://a.com https://a.com") == ["https://a.com"], "重複網址去重")
check(common.unpack_msg(common.pack_msg("看 https://a.com", True)) == ("看 https://a.com", True), "打包／解開訊息")
check(common.unpack_msg("舊版純文字".encode()) == ("舊版純文字", False), "相容舊版純文字訊息")
check(common.unpack_msg(b"{not json") == ("{not json", False), "看起來像 JSON 但不是也照常顯示")

import tkinter as tk, webbrowser
opened = []
webbrowser.open = lambda u, *a, **k: opened.append(u)
import teacher, student, ui_common
student.webbrowser.open = teacher.webbrowser.open = webbrowser.open
ui_common.fetch_marquee = lambda: None
ui_common.first_run_warning = lambda root, role: None

# 教師端：傳送視窗 → 學生收到 JSON
srv = teacher.TeacherServer(); srv.start(); time.sleep(0.3)
s = socket.create_connection(("127.0.0.1", common.TCP_PORT))
common.send_msg(s, common.T_HELLO, b'{"name":"S"}'); time.sleep(0.4)
root = tk.Tk()
app = teacher.TeacherApp(root, server=srv)
app.ask_message(); root.update()
top, box, auto, send = app.msg_dialog
box.insert("1.0", "請打開講義 https://example.com/slides 謝謝"); box.event_generate("<KeyRelease>"); auto.set(True); root.update()
send(); root.update()
s.settimeout(2); got = None
try:
    while True:
        t, p = common.recv_msg(s)
        if t == common.T_MSG: got = common.unpack_msg(p); break
except Exception: pass
check(got == ("請打開講義 https://example.com/slides 謝謝", True), "教師端傳出訊息＋自動開啟設定")
check(ui_common.load_cfg().get("autoOpenUrls") is True, "記住「自動開啟」勾選")
root.destroy()

# 學生端：顯示訊息
root = tk.Tk()
st = student.StudentApp(root, "127.0.0.1", "T"); root.update()
st.show_message("講義 https://example.com/a 和 www.example.com/b 。", False); root.update()
top, box, urls = st.last_msg
check(urls == ["https://example.com/a", "https://www.example.com/b"], "學生端找出 2 個網址")
check(len(box.tag_ranges("link")) == 4, "網址標成可點擊的連結")
btns = [w for f in top.winfo_children() if isinstance(f, tk.Frame) for w in f.winfo_children() if isinstance(w, tk.Button)]
check(len(btns) == 4, "每個網址有「開啟」「複製」按鈕")
check(opened == [], "沒勾自動開啟就不會自己開")
next(b for b in btns if "開啟" in b.cget("text")).invoke()
check(opened == ["https://example.com/a"], "按「開啟」用瀏覽器開網址")
next(b for b in btns if "複製" in b.cget("text")).invoke(); root.update()
check(root.clipboard_get() == "https://example.com/a", "按「複製」把網址放進剪貼簿")
opened.clear()
st.show_message("連結 https://a.com/1 https://a.com/2 https://a.com/3 https://a.com/4", True); root.update()
check(opened == ["https://a.com/1", "https://a.com/2", "https://a.com/3"], "自動開啟最多 3 個")
os.makedirs(os.path.join(here, "_shots"), exist_ok=True)
import mss, mss.tools
root.update(); top = st.last_msg[0]; top.update()
with mss.mss() as m:
    g = m.grab({"left": top.winfo_rootx(), "top": top.winfo_rooty(), "width": top.winfo_width(), "height": top.winfo_height()})
    mss.tools.to_png(g.rgb, g.size, output=os.path.join(here, "_shots", "student-msg.png"))
root.destroy()
print("ALL", ok, "passed")
