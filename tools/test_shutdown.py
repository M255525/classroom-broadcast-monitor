"""老師關閉教師端 → 學生端倒數後自動關閉（重新開啟教師端會取消）；網路斷線 → 不關、會重連
開真的 student.py（需 Xvfb＋python3.12）。用 CBM_CLOSE_DELAY 把 5 分鐘縮短成幾秒來測。"""
import os, socket, subprocess, sys, tempfile, time
here = os.path.dirname(os.path.abspath(__file__)); app = os.path.join(here, "..", "app")
sys.path.insert(0, app)
import teacher
DELAY = 5
ok = 0
def check(c, m):
    global ok
    if not c: raise AssertionError(m)
    ok += 1; print("ok", m)

PROCS = []
import atexit
atexit.register(lambda: [p.kill() for p in PROCS if p.poll() is None])   # 測試失敗也不留下學生端


def start_student(name):
    env = dict(os.environ, APPDATA=tempfile.mkdtemp(), CBM_CLOSE_DELAY=str(DELAY))
    p = subprocess.Popen([sys.executable, "student.py", "--teacher", "127.0.0.1", "--name", name],
                         cwd=app, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    PROCS.append(p)
    return p

def wait_for(fn, sec):
    end = time.time() + sec
    while time.time() < end:
        if fn(): return True
        time.sleep(0.2)
    return False

import common
check(common.VERSION and open(os.path.join(app, "student.py"), encoding="utf-8").read().count('"CBM_CLOSE_DELAY", "300"') == 1,
      "預設倒數 300 秒（5 分鐘）")
srv = teacher.TeacherServer(); srv.start(); time.sleep(0.3)
a, b = start_student("A"), start_student("B")
check(wait_for(lambda: len(srv.client_list()) == 2, 15), "兩台學生端連上")
check(srv.shutdown() == 2, "教師端通知 2 台下課")
time.sleep(2)
check(a.poll() is None and b.poll() is None, "通知後不會馬上關（倒數中）")
check(wait_for(lambda: a.poll() is not None and b.poll() is not None, DELAY + 6), f"倒數 {DELAY} 秒後自動關閉")
check(a.returncode == 0 and b.returncode == 0, "學生端正常結束（不是當掉）")

# 倒數期間老師重新開啟教師端 → 取消倒數
srv.closing = False
c = start_student("C")
check(wait_for(lambda: any(x.name == "C" for x in srv.client_list()), 15), "第三台連上")
srv.shutdown(); time.sleep(1.5)
srv.closing = False                          # 模擬老師重新開啟教師端
check(wait_for(lambda: any(x.name == "C" and x.alive for x in srv.client_list()), DELAY), "倒數中重新連上教師端")
time.sleep(DELAY + 2)
check(c.poll() is None, "重新連上後取消倒數，不會關閉")

# 網路斷線（沒有通知）：不倒數，只重連
for x in srv.client_list():
    x.sock.shutdown(socket.SHUT_RDWR); x.close()
time.sleep(DELAY + 2)
check(c.poll() is None, "網路斷線不會關閉")
check(wait_for(lambda: any(x.name == "C" and x.alive for x in srv.client_list()), 15), "斷線後自動重連")
c.terminate(); c.wait()
print("ALL", ok, "passed")
