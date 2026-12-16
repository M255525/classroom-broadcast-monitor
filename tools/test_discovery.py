"""測試學生端自動找教師端：本機 IP、探詢、網段掃描、探詢不會變成學生"""
import os, sys, time, types, socket
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, '..', 'app'))
for m in ('tkinter', 'tkinter.simpledialog', 'tkinter.ttk'):
    sys.modules.setdefault(m, types.ModuleType(m))
sys.modules['tkinter'].Tk = sys.modules['tkinter'].Frame = object
import PIL; sys.modules.setdefault('PIL.ImageTk', types.ModuleType('ImageTk')); PIL.ImageTk = sys.modules['PIL.ImageTk']
import common, teacher
teacher.grab_jpeg = lambda s, w, q: b'x'
class FakeMss:
    def __enter__(self): return self
    def __exit__(self, *a): pass
teacher.mss.mss = FakeMss
ok = 0
def check(c, m):
    global ok
    if not c: raise AssertionError(m)
    ok += 1; print('ok', m)

ips = common.local_ips()
check(ips and all(not ip.startswith('127.') for ip in ips), f'本機區網 IP：{ips}')
h = common.subnet_hosts(['192.168.1.23'])
check(len(h) == 254 and h[0] == '192.168.1.23' and '192.168.1.254' in h, '網段清單 1～254、本機排第一')
check(not common.probe(ips[0], 0.5), '教師端還沒開：探詢失敗')
t = time.time(); check(common.scan_subnets(ips, timeout=0.3) is None, f'教師端還沒開：掃描找不到（{time.time()-t:.1f} 秒）')

srv = teacher.TeacherServer(); srv.start(); time.sleep(0.4)
check(common.probe(ips[0]), '探詢本機 IP：是教師端')
check(common.probe('127.0.0.1'), '探詢 127.0.0.1：是教師端')
t = time.time(); found = common.scan_subnets(ips)
check(found in ips, f'掃描同網段找到教師端 {found}（{time.time()-t:.1f} 秒）')
time.sleep(0.5)
check(len(srv.client_list()) == 0, '探詢連線不會出現在監看牆')
b = common.listen_beacon(3)
print('   廣播信標（雲端容器可能收不到，不影響）：', b)
# 正常學生仍可連線
s = socket.create_connection(('127.0.0.1', common.TCP_PORT))
common.send_msg(s, common.T_HELLO, b'{"name":"A"}'); time.sleep(0.4)
check([c.name for c in srv.client_list()] == ['A'], '正常 HELLO 的學生照常登記')
s.close()
# 亂送資料的連線會被關掉，不登記
j = socket.create_connection(('127.0.0.1', common.TCP_PORT)); common.send_msg(j, common.T_THUMB, b'zz'); time.sleep(0.4)
check(all(c.name != '127.0.0.1' for c in srv.client_list()), '沒先打招呼的連線不登記')
print('ALL', ok, 'passed')
