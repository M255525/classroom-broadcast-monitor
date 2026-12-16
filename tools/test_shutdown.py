"""老師關閉教師端 → 學生端自動關閉；網路斷線 → 學生端不關、會重連（開真的 student.py，需 Xvfb＋python3.12）"""
import os, socket, subprocess, sys, tempfile, time
here = os.path.dirname(os.path.abspath(__file__)); app = os.path.join(here, "..", "app")
sys.path.insert(0, app)
import teacher
ok = 0
def check(c, m):
    global ok
    if not c: raise AssertionError(m)
    ok += 1; print("ok", m)

def start_student(name):
    env = dict(os.environ, APPDATA=tempfile.mkdtemp())
    return subprocess.Popen([sys.executable, "student.py", "--teacher", "127.0.0.1", "--name", name],
                            cwd=app, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def wait_for(fn, sec):
    end = time.time() + sec
    while time.time() < end:
        if fn(): return True
        time.sleep(0.2)
    return False

srv = teacher.TeacherServer(); srv.start(); time.sleep(0.3)
a, b = start_student("A"), start_student("B")
check(wait_for(lambda: len(srv.client_list()) == 2, 15), "兩台學生端連上")
n = srv.shutdown()
check(n == 2, "教師端通知 2 台下課")
check(wait_for(lambda: a.poll() is not None and b.poll() is not None, 8), "學生端在提示後自動關閉")
check(a.returncode == 0 and b.returncode == 0, "學生端正常結束（不是當掉）")

# 網路斷線（教師端沒有通知就消失）：學生端應該留著並重連
c = start_student("C")
check(wait_for(lambda: any(x.name == "C" for x in srv.client_list()), 15), "第三台連上")
for x in srv.client_list():
    x.sock.shutdown(socket.SHUT_RDWR); x.close()      # 模擬斷線
time.sleep(4)
check(c.poll() is None, "斷線時學生端不會關閉")
check(wait_for(lambda: any(x.name == "C" and x.alive for x in srv.client_list()), 15), "斷線後自動重連")
c.terminate(); c.wait()
print("ALL", ok, "passed")
