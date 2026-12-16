"""模擬多台學生電腦（測試用）：照真正的協定連到教師端，傳假桌面畫面、接收設定與廣播"""
import io
import json
import random
import socket
import threading
import time

from PIL import Image, ImageDraw, ImageFont

import common

FONT_PATHS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
              "C:/Windows/Fonts/msjh.ttc"]


def _font(size):
    for p in FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def fake_desktop(i, w=1920, h=1080):
    """畫一張像桌面的假畫面：背景、兩個視窗、標題文字"""
    rnd = random.Random(i)
    img = Image.new("RGB", (w, h), (30 + rnd.randint(0, 40), 70 + rnd.randint(0, 60), 120 + rnd.randint(0, 80)))
    d = ImageDraw.Draw(img)
    for k in range(2):
        x, y = rnd.randint(40, 700), rnd.randint(40, 400)
        ww, hh = rnd.randint(700, 1100), rnd.randint(420, 620)
        d.rectangle([x, y, x + ww, y + hh], fill=(248, 248, 248), outline=(80, 80, 80), width=2)
        d.rectangle([x, y, x + ww, y + 40], fill=(60, 90, 160) if k == 0 else (90, 90, 90))
        for r in range(8):
            d.rectangle([x + 30, y + 70 + r * 50, x + 30 + rnd.randint(200, ww - 60), y + 90 + r * 50],
                        fill=(200, 205, 215))
    d.rectangle([0, h - 48, w, h], fill=(20, 20, 28))
    d.text((60, 60), f"第{i}台", fill="white", font=_font(120))
    return img


def jpeg_of(img, width, quality):
    if img.width > width:
        img = img.resize((width, int(img.height * width / img.width)), Image.BILINEAR)
    b = io.BytesIO()
    img.save(b, "JPEG", quality=quality)
    return b.getvalue()


class FakeStudent:
    def __init__(self, i, host="127.0.0.1"):
        self.i, self.host = i, host
        self.desktop = fake_desktop(i)
        self.cfg = {"interval": 1.0, "width": 1024, "quality": 50}
        self.configs, self.types, self.frames, self.bytes_in = [], [], 0, 0
        self.stop = threading.Event()
        self.sock = socket.create_connection((host, common.TCP_PORT))
        common.send_msg(self.sock, common.T_HELLO, json.dumps({"name": f"第{i}台"}).encode())
        self._cache = {}
        threading.Thread(target=self._send_loop, daemon=True).start()
        threading.Thread(target=self._recv_loop, daemon=True).start()

    def _jpg(self):
        key = (self.cfg["width"], self.cfg["quality"])
        if key not in self._cache:
            self._cache[key] = jpeg_of(self.desktop, *key)
        return self._cache[key]

    def _send_loop(self):
        try:
            while not self.stop.is_set():
                common.send_msg(self.sock, common.T_THUMB, self._jpg())
                self.stop.wait(self.cfg["interval"])
        except OSError:
            pass

    def _recv_loop(self):
        try:
            while not self.stop.is_set():
                t, p = common.recv_msg(self.sock)
                self.types.append(t)
                if t == common.T_CONFIG:
                    self.cfg = json.loads(p)
                    self.configs.append(self.cfg)
                elif t == common.T_BCAST_FRAME:
                    self.frames += 1
                    self.bytes_in += len(p)
        except (OSError, ConnectionError):
            pass

    def close(self):
        self.stop.set()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
            self.sock.close()
        except OSError:
            pass
