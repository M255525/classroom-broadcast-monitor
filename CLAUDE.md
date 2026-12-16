# classroom-broadcast-monitor — 教室廣播監看

區域網路教室用的 Windows 桌面軟體（Python＋tkinter）：教師端監看所有學生畫面、全螢幕廣播自己的畫面、傳文字訊息。repo 同時是 GitHub Pages 下載頁（2026-12-16 建立）。

## 結構
- `app/`：桌面程式。`common.py`（`APP_NAME`、`VERSION`、協定、截圖 `grab_jpeg`）、`ui_common.py`（關於、警語、設定檔 `%APPDATA%\ClassroomBroadcastMonitor\settings.json` 的 `warnSeen_teacher/student`）、`teacher.py`、`student.py`、`icon.ico`。
- 網站：`index.html`（CSS）＋`app.js`＋`manual.html`（改 `tools/manual_body.html` 後跑 `python tools/build_manual.py`，創作者區塊快取在 `tools/creator_block.html`）＋PWA（`manifest.json`、`service-worker.js`、`icons/`，`tools/make_icons.py` 自繪，同時產生 `app/icon.ico`）。
- `.github/workflows/pages.yml`：push master 部署網站（`upload-pages-artifact@v4`）。`build-exe.yml`：Actions 頁 Run workflow（勾「建立 Release」，版本讀 `common.py` 的 `VERSION`）或推 `v*` 標籤 → windows-latest 用 PyInstaller **--onedir＋版本資訊（`tools/make_version_info.py`）** 打包成 `ClassroomTeacher.zip`、`ClassroomStudent.zip` 並建立 Release。v1.2.0 的 --onefile exe 在使用者 Windows 上被防毒誤判隔離（「Windows 無法存取指定的裝置、路徑或檔案」），v1.2.1 起改資料夾版，不要改回 onefile。2026-12-16 確認使用者那台真正的原因是 **Windows 11「智慧型應用程式控制」擋未簽章程式**（保護歷程記錄是空的），關掉後即可執行；根治要程式碼簽章（例如微軟 Artifact/Trusted Signing），目前未做。網頁 FAQ 與手冊已寫明。Claude session 的 proxy 擋推標籤（403），所以發布一律用 Run workflow。

## 協定（`common.py`）
- UDP 50001：教師端每 2 秒廣播 `BEACON`；學生端聽到就拿到 IP。TCP 50000：主連線，訊息格式 `!BI`（1 byte 種類＋4 byte 長度）＋內容。
- 種類：HELLO（名稱 JSON）、THUMB（學生畫面 JPEG）、BCAST_START／FRAME／STOP、MSG（UTF-8 文字）、CONFIG（教師 → 學生 `{interval,width,quality}`，學生端夾在 0.3～10 秒、240～1920px、品質 20～90）。

## 20～40 台（v1.1.0）
- `common.thumb_profile(n)`：≤10 台 1 秒／1024px、≤20 台 1.5 秒／800px、其餘 2 秒／640px；放大檢視的那台用 `FOCUS_PROFILE`（0.5 秒／1280px）。`TeacherServer.apply_profiles()` 只在設定變了才送 CONFIG。
- 廣播 `BCAST_PRESETS`（清晰／標準／省頻寬）＋`auto_bcast(n)`（≤10 標準、≤20 折衷 1440/55/5、其餘省頻寬 1280/50/4）。教師端「廣播畫質」下拉切換，狀態列顯示即時 Mbps。
- 監看牆：Canvas＋捲軸；格子「自動」依台數（`auto_tile_width`）再撐滿寬度（取 20 倍數避免拖拉時一直重排），或手動大／中／小；依名稱自然排序；只有 `seq` 變了才解碼（`Image.draft` 低解析度解碼）。
## 自動找教師端（v1.2.0）
- 學生端 `find_teacher()`：`listen_beacon(4)` → 設定檔 `lastTeacher`（連上就存）用 `probe()` → `scan_subnets(local_ips())`（每個 /24 的 1～254，本機排第一，64 執行緒、每個 0.6 秒）。`--teacher` 直接指定。
- 教師端收到第一則訊息才決定：`T_PROBE` → 回 `T_PROBE+BEACON` 並關閉（不出現在監看牆）；`T_HELLO` → `_register()`；其他 → 關閉。
- `local_ips()` 用 10.255.255.255 選網卡＋`gethostbyname_ex`，排除 127.／169.254.；沒網路（教室常見）時不再依賴 8.8.8.8。教師端上方顯示 IP＋「📋 複製 IP」。
- 網頁讀不到區網 IP（瀏覽器隱私限制），產生器只在不同網段時需要。

- `STALE_SEC` 6 秒標無回應；socket `settimeout(DROP_SEC=30)` 讓斷電的學生自動移除。
- 教師端每位學生一條送出執行緒：控制訊息先送、畫面只留最新一張。學生端**只在收到 START 後才顯示 FRAME**，避免 STOP 之後殘留的畫面又把全螢幕打開。

## 教師端跑馬燈（v1.2.2）
- `ui_common.MarqueeBar`：和網頁同一個 GAS 公告（POST `{serial:''}` → `marquee[]`），每 20 分鐘更新，每秒 90px、滑鼠移入暫停、不可關；`[文字](網址)` 只顯示文字、點擊開第一個連結。公告快取在設定檔 `marquee`（教室沒網路時用），沒公告就不顯示。背景執行緒只寫 `_pending`，由主執行緒 `_tick` 套用（Tk 不能跨執行緒）。測試 `tools/test_marquee.py`（8 項，需 Xvfb）。

## 下課自動關閉（v1.2.3）
- 教師端關閉視窗（`on_close`）→ `TeacherServer.shutdown()`（設 `closing`，之後拒收新連線）對每台送 `T_SHUTDOWN=9`（清掉待送畫面、最多等 1.5 秒送完）→ 學生端 `close_at` 倒數 `SHUTDOWN_DELAY`（**預設 300 秒＝5 分鐘**，2026-12-16 使用者要求；環境變數 `CBM_CLOSE_DELAY` 可改，測試用）後 `root.destroy()`，狀態列顯示 m:ss。倒數期間照常找教師端，**收到教師端第一則回應**才算連上並取消倒數（只連上 TCP 不算，否則正在關閉的教師端也會取消倒數）。
- 只有收到 `T_SHUTDOWN` 才倒數；網路斷線、教師端當機時學生端只重連，不倒數。測試 `tools/test_shutdown.py`（開真的 student.py，11 項）。

## 訊息與網址（v1.2.4）
- `T_MSG` 內容改 JSON `{text, open}`（`pack_msg`／`unpack_msg`，相容舊版純文字）。`find_urls`／`url_spans`：http(s) 與 `www.`（補 https），去掉中英文結尾標點、去重、最多 5 個。
- 教師端傳送視窗：多行輸入、偵測網址數、「在學生電腦自動開啟網址」勾選（記在設定檔 `autoOpenUrls`）。學生端訊息框：網址藍色可點，每個網址有「開啟」「複製」按鈕；`open` 時自動 `webbrowser.open` 最多 3 個。測試 `tools/test_message.py`（17 項）。

## Mac 版（v1.3.0）
- `common.IS_MAC`／`UI_FONT`（Mac PingFang TC、Windows Microsoft JhengHei、Linux Noto Sans CJK TC），所有字型都用 `UI_FONT`。設定檔 Mac 在 `~/Library/Application Support/ClassroomBroadcastMonitor`（有 `APPDATA` 環境變數時優先，測試靠它）。
- `mac_screen_permission()`：ctypes 呼叫 CoreGraphics `CGPreflightScreenCaptureAccess`／`CGRequestScreenCaptureAccess`；`ui_common.check_mac_permission()` 跳說明＋「開啟系統設定」。學生端開啟 0.8 秒後檢查，教師端按開始廣播時檢查。
- 學生端廣播視窗在 Mac 不用 overrideredirect，改 `-fullscreen`（蓋過選單列／Dock）；右鍵選單綁 Button-2／Button-3／Control-Click；教師端 Mac 滾輪用 `-delta`。
- 打包：`build-exe.yml` 三個 job：`windows`、`mac`（matrix `macos-15`＝AppleSilicon、`macos-15-intel`＝Intel，`--windowed` .app，`plutil` 寫版本與 `NSLocalNetworkUsageDescription`／`NSScreenCaptureUsageDescription`，`codesign -s -` ad-hoc，`ditto -c -k --keepParent` 壓 zip）、`release`（合併 artifacts 發布）。檔名 `ClassroomTeacher-mac-AppleSilicon.zip` 等。圖示 `app/icon.icns` 由 `tools/make_icons.py` 產生。
- **Mac 版本身沒有在真的 Mac 上測過**（雲端只能打包）；沒有 Apple 開發者簽章／公證，使用者要在「隱私權與安全性」按「強制打開」。

## 原則
- 學生端右下角「畫面分享中」與首次警語是刻意的透明設計，不可做隱藏模式。
- 改版：改 `common.py` 的 `VERSION` → push → Actions「Build Windows exe」Run workflow（同時打包 Windows 與 Mac）。網站有改要把 `service-worker.js` 的 `CACHE_NAME` 尾數 +1。

## 網站（`app.js`）
- localStorage 前綴 `cbm.`：`gen`（產生器 `{ip, names, mode}`）、`fold`、`fsize`、`warnSeen`、`marquee`、`ver`（最新 Release 快取）。
- 下載按鈕指 `releases/latest/download/ClassroomTeacher.zip`／`ClassroomStudent.zip`；版本列查 GitHub API `releases/latest`（404＝尚未發布）。
- 啟動檔產生器：IP 驗證 IPv4；名稱只留 `\p{L}\p{N} _.-`（避免 .bat 被破壞）、去重、最多 60；.bat 用 CRLF、`chcp 65001`。範例 IP 192.168.1.10 為虛構。
- Mac 下載區是預設收合的 `<details id="mac">`，網址帶 `#mac` 會自動展開（手冊連到 `index.html#mac`）。
- 備份 JSON `{app:'classroom-broadcast-monitor', gen}`。測試掛鉤 `window._tool`。visitor-badge `m255525.classroombroadcastmonitor`（手冊 `.manual`）。
- 首頁底部「關於本工具」卡片（`#about`，2026-12-16 加）直接列出創作者、操作手冊、使用警語、加入主畫面、訪客數；**首頁計數器不要 lazy、也不要只放在 ⚙ 裡**（原本只在設定收合區，一般造訪不會計數）。`feedback.js` 是意見回饋按鈕，正本在工作區 `小工具/feedback-box/`，不要直接改這份。
- 標準配備：跑馬燈（每秒 90px、最短 10 秒；2026-12-16 使用者嫌 150px 太快）、⚙ 常用設定（資料／顯示／關於本工具）、首訪警語、手冊創作者、PWA、訪客數。

## 測試
- `python tools/test_protocol.py`：無畫面環境下用假截圖跑教師端伺服器與協定。
- `python tools/test_discovery.py`：本機 IP、網段清單、探詢、掃描、探詢不登記、沒打招呼的連線不登記（10 項）。
- `python tools/test_load.py 40`：40 台模擬學生（`tools/fake_students.py` 畫假桌面）：人數規則、全連上、CONFIG、放大檢視、廣播張數與流量、訊息、半數離線、斷電逾時（17 項）。
- `python tools/gui_demo.py 40 [截圖資料夾]`：開真的教師端視窗接 40 台模擬學生並截圖（Linux 用 Xvfb＋有 tkinter 的 python3.12）。
- `python tools/test_shutdown.py`：老師關閉 → 學生端自動關閉；斷線 → 不關且重連（Xvfb＋python3.12）。
- `python tools/test_message.py`：訊息與網址（Xvfb＋python3.12）。
- `python tools/test_marquee.py`：教師端跑馬燈（Xvfb＋python3.12）。
- `python tools/e2e_site.py`：Playwright 測下載頁標準配備與產生器。
