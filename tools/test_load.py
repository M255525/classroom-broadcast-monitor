"""壓力測試：40 台模擬學生同時連線（不需要螢幕）
python tools/test_load.py [人數]"""
import os
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "app"))
sys.path.insert(0, here)
import types  # noqa: E402
for m in ("tkinter", "tkinter.simpledialog", "tkinter.ttk"):
    sys.modules.setdefault(m, types.ModuleType(m))
sys.modules["tkinter"].Tk = sys.modules["tkinter"].Frame = object
import PIL  # noqa: E402
sys.modules.setdefault("PIL.ImageTk", types.ModuleType("ImageTk"))
PIL.ImageTk = sys.modules["PIL.ImageTk"]

import common  # noqa: E402
import teacher  # noqa: E402
from fake_students import FakeStudent, fake_desktop, jpeg_of  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
teacher_screen = fake_desktop(0)
teacher.grab_jpeg = lambda sct, w, q: jpeg_of(teacher_screen, w, q)


class FakeMss:
    def __enter__(self): return self
    def __exit__(self, *a): pass


teacher.mss.mss = FakeMss
ok = 0


def check(c, msg):
    global ok
    if not c:
        raise AssertionError(msg)
    ok += 1
    print("ok", msg)


# 規則（純函式）
check(common.thumb_profile(3)["interval"] == 1.0 and common.thumb_profile(15)["interval"] == 1.5
      and common.thumb_profile(40)["interval"] == 2.0, "人數 → 監看更新頻率（1／1.5／2 秒）")
check(common.auto_bcast(5)[0] == "標準" and common.auto_bcast(15)[0] == "折衷"
      and common.auto_bcast(35)[0] == "省頻寬", "人數 → 自動廣播畫質")
check(teacher.auto_tile_width(3) > teacher.auto_tile_width(12) > teacher.auto_tile_width(40), "人數越多格子越小")
check(teacher.columns_for(1320, teacher.auto_tile_width(40)) >= 6, "40 台時寬螢幕一排至少 6 格")
check(sorted(["第10台", "第2台", "第1台"], key=teacher.natural_key) == ["第1台", "第2台", "第10台"], "名稱自然排序")

srv = teacher.TeacherServer()
srv.start()
time.sleep(0.3)
t0 = time.time()
studs = [FakeStudent(i + 1) for i in range(N)]
time.sleep(1.0)
check(len(srv.client_list()) == N, f"{N} 台全部連上（{time.time() - t0:.1f} 秒）")
srv.apply_profiles()
time.sleep(0.5)
exp = common.thumb_profile(N)
check(all(s.cfg == exp for s in studs), f"每台都收到人數設定：每 {exp['interval']} 秒、寬 {exp['width']}px")

# 監看：約 6 秒內每台都有新畫面
time.sleep(max(3, exp["interval"] * 2.5))
check(all(c.jpeg for c in srv.client_list()), "每台的監看畫面都收到")
thumb_kb = sum(len(c.jpeg) for c in srv.client_list()) / N / 1024
up_mbps = thumb_kb * 1024 * 8 * N / exp["interval"] / 1e6
print(f"   每張監看畫面約 {thumb_kb:.0f} KB，全班上傳給老師合計約 {up_mbps:.1f} Mbps")

# 放大檢視一台
focus = srv.client_list()[0]
srv.focus.add(focus.addr)
srv.apply_profiles()
time.sleep(0.6)
fs = next(s for s in studs if f"第{s.i}台" == focus.name)
check(fs.cfg == common.FOCUS_PROFILE, "放大檢視的那台改成清楚快速")
check(all(s.cfg == exp for s in studs if s is not fs), "其他台維持省流量設定")
srv.focus.clear()
srv.apply_profiles()

# 廣播 5 秒
for s in studs:
    s.frames = s.bytes_in = 0
srv.set_broadcast(True)
time.sleep(5)
srv.set_broadcast(False)
time.sleep(0.8)
label, (w, q, fps) = srv.bcast_params()
frames = [s.frames for s in studs]
total_mb = sum(s.bytes_in for s in studs) / 1e6
check(min(frames) >= fps * 5 * 0.6, f"廣播：每台每秒約 {sum(frames) / N / 5:.1f} 張（設定 {fps}，最少 {min(frames)} 張／5 秒）")
print(f"   廣播畫質 {label}，每張約 {total_mb * 1e6 / max(1, sum(frames)) / 1024:.0f} KB，"
      f"老師送出合計約 {total_mb * 8 / 5:.0f} Mbps")
check(all(common.T_BCAST_STOP in s.types for s in studs), "每台都收到停止廣播")

srv.send_text("請存檔")
time.sleep(0.5)
check(all(common.T_MSG in s.types for s in studs), "每台都收到訊息")

# 一半離線
for s in studs[: N // 2]:
    s.close()
time.sleep(1)
check(len(srv.client_list()) == N - N // 2, "斷線的學生自動移除")
srv.apply_profiles()
time.sleep(0.5)
exp2 = common.thumb_profile(N - N // 2)
check(all(s.cfg == exp2 for s in studs[N // 2:]), f"人數變少後自動改回每 {exp2['interval']} 秒")
# 學生電腦直接斷電（連線還在、但完全沒資料）→ 逾時移除
teacher.DROP_SEC = 3
import socket as _s  # noqa: E402
ghost = _s.create_connection(("127.0.0.1", common.TCP_PORT))
common.send_msg(ghost, common.T_HELLO, b'{"name":"ghost"}')
time.sleep(0.5)
check(any(c.name == "ghost" for c in srv.client_list()), "斷電模擬：先連上")
time.sleep(4)
check(not any(c.name == "ghost" for c in srv.client_list()), "斷電模擬：超過逾時自動移除")
print("ALL", ok, "passed")
