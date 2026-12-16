# 教室廣播監看 Classroom Broadcast Monitor

在同一個區域網路（同一台路由器或交換器底下）的教室或訓練場地使用：

- **監看**：教師端同時看到每台學生電腦的畫面，點一下可放大
- **廣播**：教師一鍵把自己的畫面全螢幕送到所有學生電腦
- **訊息**：教師輸入文字，跳到所有學生電腦上

不需要伺服器、不用註冊帳號，資料不經過網際網路。適用 1～40 台的教室，教師端會依台數自動調整畫面大小與更新頻率。

## 適合幾台電腦

| 學生台數 | 監看更新 | 廣播（自動畫質） | 建議網路 |
|---|---|---|---|
| 1～10 台 | 每 1 秒 | 標準，每秒 6 張 | Wi-Fi 可，有線更順 |
| 11～20 台 | 每 1.5 秒 | 折衷，每秒 5 張 | 有線網路 |
| 21～40 台 | 每 2 秒 | 省頻寬，每秒 4 張 | 有線千兆網路（1 Gbps） |

40 台廣播時老師電腦每秒約送出 100～200 Mbps（依畫面內容而定），請用有線網路。

🌐 官網與下載頁：<https://m255525.github.io/classroom-broadcast-monitor/>
📖 操作手冊：<https://m255525.github.io/classroom-broadcast-monitor/manual.html>

## 下載（Windows，免安裝）

| 用途 | 下載 |
|---|---|
| 老師那台 | [ClassroomTeacher.zip](https://github.com/M255525/classroom-broadcast-monitor/releases/latest/download/ClassroomTeacher.zip) |
| 學生電腦 | [ClassroomStudent.zip](https://github.com/M255525/classroom-broadcast-monitor/releases/latest/download/ClassroomStudent.zip) |

下載後**解壓縮**，打開資料夾雙擊裡面的 exe（整個資料夾要一起放，不能只拿出 exe）。
若出現「Windows 無法存取指定的裝置、路徑或檔案」，多半是防毒軟體誤判隔離：到「Windows 安全性 → 病毒與威脅防護 → 保護歷程記錄」選「允許在裝置上」。

學生端不用輸入 IP：會自動等教師端廣播、試上次連過的教師端、再掃描同網段。

第一次開啟時，Windows 防火牆會詢問，請勾選「私人網路」並按允許。
Windows 可能顯示「Windows 已保護您的電腦」（因為程式沒有付費的數位簽章），按「其他資訊 → 仍要執行」即可。

## Mac 版

| 晶片 | 教師端 | 學生端 |
|---|---|---|
| Apple 晶片（M1／M2／M3…） | [下載](https://github.com/M255525/classroom-broadcast-monitor/releases/latest/download/ClassroomTeacher-mac-AppleSilicon.zip) | [下載](https://github.com/M255525/classroom-broadcast-monitor/releases/latest/download/ClassroomStudent-mac-AppleSilicon.zip) |
| Intel | [下載](https://github.com/M255525/classroom-broadcast-monitor/releases/latest/download/ClassroomTeacher-mac-Intel.zip) | [下載](https://github.com/M255525/classroom-broadcast-monitor/releases/latest/download/ClassroomStudent-mac-Intel.zip) |

第一次打開會被擋（沒有付費的 Apple 開發者簽章）：到「系統設定 → 隱私權與安全性」按「強制打開」。還要允許「區域網路」與「螢幕錄製」權限，詳見[操作手冊](https://m255525.github.io/classroom-broadcast-monitor/manual.html#mac)。

## 用 Python 原始碼執行

```
cd app
pip install -r requirements.txt
python teacher.py                                   # 老師那台
python student.py                                   # 學生電腦（不用輸入 IP，自動找教師端）
python student.py --teacher 192.168.1.10 --name 第2台   # 找不到時直接指定
```

## 專案結構

```
app/                程式本體（Python + tkinter）
  teacher.py        教師端
  student.py        學生端
  common.py         網路協定、截圖、版本號
  ui_common.py      關於、警語、設定檔
tools/              測試：test_protocol.py、test_discovery.py、test_load.py（模擬 40 台）、gui_demo.py、e2e_site.py
index.html, app.js  下載頁（GitHub Pages）
manual.html         操作手冊
.github/workflows/  pages.yml 部署網站、build-exe.yml 自動打包 exe
```

## 發布新版本

1. 改 `app/common.py` 的 `VERSION`
2. commit 並 push
3. 到 GitHub 的 **Actions → Build Windows exe → Run workflow**（勾「建立 Release」）
4. 雲端自動打包兩個 exe，用 VERSION 建立 Release（例如 v1.2.1），下載頁按鈕自動指到最新版
（也可以推 `v` 開頭的標籤觸發。）

## ⚠ 使用聲明

- 本程式會把學生電腦的畫面傳給教師端，**只能用在你有權管理的電腦**（例如自己的教室、公司訓練教室），並須**事先告知使用者**畫面會被看到。未經同意監看他人電腦，可能違反《個人資料保護法》或其他法規。
- 學生端右下角會一直顯示「畫面分享中」，請勿修改程式隱藏它來暗中監看。
- 畫面在區域網路內以**未加密**方式傳送，只適合在信任的內部網路使用。
- 本程式為非官方工具，與 Microsoft、Python Software Foundation、GitHub 等無隸屬或合作關係，相關名稱為其所有者的商標。

## 授權

[MIT License](LICENSE) © 2026 Mark Tsai（蔡豐全）
免費使用、可修改、可再散布，但須保留著作權聲明；程式「現況提供」，作者不負任何保證責任。
