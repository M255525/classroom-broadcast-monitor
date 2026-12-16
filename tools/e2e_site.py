# Playwright 測下載頁：標準配備＋產生器（自己在 port 8951 起伺服器）
import os, sys, json, subprocess, time
from playwright.sync_api import sync_playwright
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
shots = sys.argv[1] if len(sys.argv) > 1 else None
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8951'], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1); URL = 'http://localhost:8951/'
ok = 0; errs = []
def check(c, m):
    global ok
    if not c: raise AssertionError(m)
    ok += 1; print('ok', m)
def routes(ctx, release):
    ctx.route('**/script.google.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({'marquee': ['測試公告一', '[連結](https://example.com) 測試二']})))
    ctx.route('**/api.github.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({'tag_name': 'v1.0.0', 'published_at': '2026-12-16T01:00:00Z'})) if release else r.fulfill(status=404, body='{}'))
    ctx.route(lambda u: 'fonts.g' in u or 'visitor-badge' in u, lambda r: r.abort())
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1280, 'height': 900}, accept_downloads=True); routes(ctx, False)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(800)
        check(pg.is_visible('#modal.show') and '使用警語' in pg.inner_text('#modalBox'), '首訪警語自動跳出')
        if shots: pg.screenshot(path=os.path.join(shots, '1-warn.png'))
        pg.click('[data-act=close]')
        check(pg.is_visible('#marqueeBar.show') and '測試公告一' in pg.inner_text('#marqueeTrack'), '跑馬燈顯示')
        d = float(pg.eval_on_selector('#marqueeTrack', 'e=>parseFloat(e.style.animationDuration)'))
        check(d >= 10, f'跑馬燈速度（{d:.1f}s，最短 10 秒）')
        check('準備中' in pg.inner_text('#verLine'), '尚未發布時顯示準備中')
        check('待輸入' in pg.inner_text('#gStatus'), '產生器空白時顯示待輸入')
        pg.fill('#gIp', '192.168.1.999'); check('格式不對' in pg.inner_text('#gStatus'), 'IP 錯誤提示')
        pg.click('[data-act=example]'); pg.wait_for_timeout(200)
        check(pg.locator('.pc').count() == 2 and '範例資料' in pg.inner_text('#gList'), '套用範例產生 2 個啟動檔並標範例')
        pg.fill('#gNames', '第1排-左\n壞&名"稱%\n第1排-左\n')
        names = pg.evaluate('_tool.files().map(f=>f.file)')
        check(names == ['學生端-第1排-左.bat', '學生端-壞名稱.bat'], f'名稱清理與去重 {names}')
        bat = pg.evaluate('_tool.batFor("第1排-左")')
        check('\r\n' in bat and '--teacher 192.168.1.10' in bat and 'ClassroomStudent.exe' in bat and 'chcp 65001' in bat, '.bat 內容正確（CRLF、IP、exe）')
        with pg.expect_download() as dl: pg.click('[data-dl="0"]')
        check(dl.value.suggested_filename == '學生端-第1排-左.bat', '下載啟動檔')
        pg.select_option('#gMode', 'py'); check('pythonw student.py' in pg.inner_text('#gPreview'), 'Python 模式')
        check('192.168.1.10' in pg.evaluate('_tool.mdNotes()'), 'Markdown 教室設定')
        # 設定
        pg.click('[data-act=settings]')
        check(pg.locator('.set-sec').count() == 3, '⚙ 三區（資料／顯示／關於）')
        pg.click('[data-act=foldall]')
        check('Mark Tsai' in pg.inner_text('#modalBox') and 'manual.html#creator' in pg.inner_html('#modalBox'), '關於本工具＋創作者連結')
        pg.click('[data-fontsize=xl]'); check(pg.evaluate('document.documentElement.dataset.fsize') == 'xl', '大字')
        with pg.expect_download() as dl: pg.click('[data-act=backup]')
        bpath = dl.value.path(); bk = json.load(open(bpath, encoding='utf-8'))
        check(bk['app'] == 'classroom-broadcast-monitor' and bk['gen']['ip'] == '192.168.1.10', '下載備份')
        pg.click('[data-act=wipe]'); pg.click('[data-act=wipeYes]'); pg.wait_for_timeout(200)
        check(pg.input_value('#gIp') == '', '清除資料')
        pg.click('[data-act=settings]'); pg.set_input_files('#restoreFile', bpath); pg.wait_for_timeout(500)
        check(pg.input_value('#gIp') == '192.168.1.10' and pg.input_value('#gMode') == 'py', '從備份還原')
        pg.wait_for_timeout(800)
        check(pg.evaluate('navigator.serviceWorker.getRegistration().then(r=>!!r)'), 'Service Worker 註冊')
        mf = pg.evaluate('fetch("manifest.json").then(r=>r.json())'); check(mf['name'] == '教室廣播監看' and len(mf['icons']) == 3, 'manifest')
        pg.reload(); pg.wait_for_timeout(500); check(not pg.is_visible('#modal.show'), '第二次不跳警語')
        if shots: pg.screenshot(path=os.path.join(shots, '2-main.png'), full_page=True)
        pg.goto(URL + 'manual.html'); check(pg.locator('#creator .mk-creator').count() == 1 and '蔡豐全' in pg.inner_text('#creator'), '手冊創作者區塊')
        ctx.close()
        # 有 Release、手機寬度
        ctx = b.new_context(viewport={'width': 390, 'height': 844}); routes(ctx, True)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(800); pg.click('[data-act=close]')
        check('v1.0.0' in pg.inner_text('#verLine'), '顯示最新版本')
        check(pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), '390px 不橫捲')
        if shots: pg.screenshot(path=os.path.join(shots, '3-mobile.png'), full_page=True)
        b.close()
    check(not errs, f'無 pageerror {errs}')
    print('ALL', ok, 'passed')
finally:
    srv.terminate()
