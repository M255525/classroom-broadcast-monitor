# 程式自繪圖示：螢幕＋廣播波紋＋三台小螢幕（網站 PWA 與 Windows .ico 共用）
import os
from PIL import Image, ImageDraw
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, '..')
NAVY, AMBER, WHITE, SKY = (27, 42, 74), (245, 166, 35), (248, 246, 240), (120, 170, 230)

def draw(size, pad):
    S = 1024; im = Image.new('RGBA', (S, S), NAVY + (255,)); d = ImageDraw.Draw(im)
    p = int(S * pad); w = S - 2 * p
    def X(v): return p + v * w
    # 大螢幕
    d.rounded_rectangle([X(.18), X(.10), X(.82), X(.52)], radius=int(w*.04), fill=WHITE)
    d.rectangle([X(.22), X(.14), X(.78), X(.48)], fill=SKY)
    d.rectangle([X(.46), X(.52), X(.54), X(.58)], fill=WHITE)
    # 廣播波紋
    for i, r in enumerate((.07, .13, .19)):
        d.arc([X(.5 - r), X(.31 - r), X(.5 + r), X(.31 + r)], 200, 340, fill=AMBER, width=int(w*.025))
    d.ellipse([X(.47), X(.28), X(.53), X(.34)], fill=AMBER)
    # 三台小螢幕
    for cx in (.2, .5, .8):
        d.rounded_rectangle([X(cx - .13), X(.66), X(cx + .13), X(.86)], radius=int(w*.02), fill=WHITE)
        d.rectangle([X(cx - .11), X(.68), X(cx + .11), X(.84)], fill=AMBER if cx == .5 else SKY)
    return im.resize((size, size), Image.LANCZOS)

draw(192, .06).save(os.path.join(root, 'icons', 'icon-192.png'))
draw(512, .06).save(os.path.join(root, 'icons', 'icon-512.png'))
draw(512, .16).save(os.path.join(root, 'icons', 'icon-maskable-512.png'))
draw(256, .04).save(os.path.join(root, 'app', 'icon.ico'), sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
draw(1024, .08).save(os.path.join(root, 'app', 'icon.icns'))   # Mac app 圖示
print('icons ok')
