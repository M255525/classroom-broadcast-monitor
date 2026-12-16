# 無畫面環境測試：假截圖＋假 tkinter，跑教師端伺服器與協定
import os, sys, json, socket, time, types
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(here, '..', 'app'))
tk = types.ModuleType('tkinter'); tk.Tk = tk.Frame = object; sys.modules.setdefault('tkinter', tk)
sys.modules.setdefault('tkinter.simpledialog', types.ModuleType('simpledialog'))
sys.modules.setdefault('tkinter.ttk', types.ModuleType('ttk'))
import PIL; sys.modules.setdefault('PIL.ImageTk', types.ModuleType('ImageTk')); PIL.ImageTk = sys.modules['PIL.ImageTk']
import common, teacher
teacher.grab_jpeg = lambda s, w, q: b'\xff\xd8FAKE'
class FakeMss:
    def __enter__(self): return self
    def __exit__(self, *a): pass
teacher.mss.mss = FakeMss
ok = 0
def check(c, msg):
    global ok
    assert c, msg; ok += 1; print('ok', msg)
srv = teacher.TeacherServer(); srv.start(); time.sleep(.3)
s = socket.create_connection(('127.0.0.1', common.TCP_PORT))
common.send_msg(s, common.T_HELLO, json.dumps({'name': '第2台'}).encode())
common.send_msg(s, common.T_THUMB, b'jpeg'); time.sleep(.3)
c = srv.client_list()[0]
check(c.name == '第2台', '名稱收到'); check(c.jpeg == b'jpeg', '學生畫面收到')
srv.set_broadcast(True); time.sleep(.5); srv.send_text('請存檔'); srv.set_broadcast(False)
s.settimeout(1); seen = []
try:
    while True: seen.append(common.recv_msg(s))
except Exception: pass
types_ = [t for t, _ in seen if t != common.T_CONFIG]
check(any(t == common.T_CONFIG for t, _ in seen), '收到人數設定')
check(types_[0] == common.T_BCAST_START, '先收到開始廣播')
check(common.T_BCAST_FRAME in types_, '收到廣播畫面')
check(any(t == common.T_MSG and common.unpack_msg(p) == ('請存檔', False) for t, p in seen), '收到中文訊息')
check(common.T_BCAST_STOP in types_, '收到停止廣播')
s.close(); time.sleep(.5)
check(not srv.client_list(), '斷線後移除學生')
check(common.VERSION, '版本號 ' + common.VERSION)
print('ALL', ok, 'passed')
