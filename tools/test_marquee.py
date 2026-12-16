"""教師端跑馬燈：解析、快取、移動、滑鼠移入暫停（Linux 用 Xvfb＋python3.12）"""
import os, sys, time, tempfile
os.environ["APPDATA"] = tempfile.mkdtemp()
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(here, "..", "app"))
import tkinter as tk
import ui_common
ok = 0
def check(c, m):
    global ok
    if not c: raise AssertionError(m)
    ok += 1; print("ok", m)
t, links = ui_common.parse_marquee(["📢 新工具上線", "[創業島](https://example.com/a) 歡迎逛逛", ""])
check(t == "📢 新工具上線　★　創業島 歡迎逛逛" and links == ["https://example.com/a"], "解析公告與連結")
root = tk.Tk(); root.geometry("900x200")
top = tk.Frame(root, height=40, bg="grey"); top.pack(fill="x")
ui_common.fetch_marquee = lambda: ["測試公告一", "[連結](https://example.com) 測試二"]
bar = ui_common.MarqueeBar(root, before=top)
for _ in range(20): root.update(); time.sleep(0.05)
check(bar.shown and bar.text_id is not None, "有公告就顯示在最上方")
check(root.pack_slaves()[0] is bar, "排在工具列上面")
check(ui_common.load_cfg().get("marquee") == ["測試公告一", "[連結](https://example.com) 測試二"], "公告存進設定檔（沒網路時用）")
x0 = bar.canvas.coords(bar.text_id)[0]
for _ in range(20): root.update(); time.sleep(0.05)
x1 = bar.canvas.coords(bar.text_id)[0]; v = (x0 - x1) / 1.0
check(50 < v < 130, f"往左移動，約每秒 {v:.0f}px（設定 90）")
bar.paused = True; x2 = bar.canvas.coords(bar.text_id)[0]
for _ in range(10): root.update(); time.sleep(0.05)
check(bar.canvas.coords(bar.text_id)[0] == x2, "滑鼠移入時暫停")
bar.paused = False
bar.canvas.move(bar.text_id, -5000, 0)
for _ in range(3): root.update(); time.sleep(0.05)
check(bar.canvas.coords(bar.text_id)[0] > 0, "跑完從右邊重新進場")
root.destroy()
# 沒網路、沒快取 → 不顯示
os.environ["APPDATA"] = tempfile.mkdtemp()
root = tk.Tk(); top = tk.Frame(root); top.pack()
ui_common.fetch_marquee = lambda: None
bar = ui_common.MarqueeBar(root, before=top)
for _ in range(5): root.update(); time.sleep(0.05)
check(not bar.shown, "沒公告（教室沒網路、沒快取）就不顯示")
root.destroy()
print("ALL", ok, "passed")
