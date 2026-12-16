"""實際開教師端視窗＋N 台模擬學生，截圖檢查版面（Linux 需 Xvfb；Windows 直接跑）
python tools/gui_demo.py [人數] [截圖資料夾]"""
import os
import sys
import time
import tkinter as tk

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "app"))
sys.path.insert(0, here)
import mss  # noqa: E402
import ui_common  # noqa: E402
import teacher  # noqa: E402
from fake_students import FakeStudent  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "_shots")
os.makedirs(OUT, exist_ok=True)
ui_common.first_run_warning = lambda root, role: None   # 截圖時不跳警語
ui_common.fetch_marquee = lambda: ["📢 跑馬燈測試公告：創業島上線了！", "[連結範例](https://example.com) 第二則公告"]

srv = teacher.TeacherServer()
srv.start()
root = tk.Tk()
app = teacher.TeacherApp(root, server=srv)
root.geometry("1340x760+0+0")
studs = []
errors = []
root.report_callback_exception = lambda *a: errors.append(a)


def shot(name):
    root.update()
    with mss.mss() as s:
        img = s.grab({"left": 0, "top": 0, "width": 1340, "height": 790})
        mss.tools.to_png(img.rgb, img.size, output=os.path.join(OUT, name))


steps = [
    (0.5, lambda: studs.extend(FakeStudent(i + 1) for i in range(N))),
    (6.0, lambda: shot(f"teacher-{N}.png")),
    (0.2, lambda: app.canvas.yview_moveto(1.0)),
    (1.0, lambda: shot(f"teacher-{N}-scrolled.png")),
    (0.2, lambda: (app.cb_tile.set("大"), app.refresh(force=True, schedule=False))),
    (1.5, lambda: shot(f"teacher-{N}-large.png")),
    (0.2, lambda: print("tiles", len(app.tiles), "cols", app.layout_key, "errors", len(errors))),
    (0.2, root.destroy),
]


def run(i=0):
    if i < len(steps):
        delay, fn = steps[i]
        root.after(int(delay * 1000), lambda: (fn(), run(i + 1)))


run()
root.mainloop()
