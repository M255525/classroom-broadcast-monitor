/* 教室廣播監看：下載頁
   標準配備（跑馬燈、⚙ 常用設定、首訪警語、手冊／創作者／加入主畫面／訪客數、備份還原、大字）
   ＋學生端啟動檔產生器＋最新版本查詢。 */
(function(){
'use strict';
var PFX = 'cbm.', APP = 'classroom-broadcast-monitor', REPO = 'M255525/classroom-broadcast-monitor';
function lsGet(k){ try{ return localStorage.getItem(PFX + k); }catch(e){ return null; } }
function lsSet(k, v){ try{ localStorage.setItem(PFX + k, v); }catch(e){} }
function lsDel(k){ try{ localStorage.removeItem(PFX + k); }catch(e){} }
function lsJson(k, d){ try{ var v = JSON.parse(lsGet(k)); return v == null ? d : v; }catch(e){ return d; } }
function $(id){ return document.getElementById(id); }
function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]; }); }
function today(){ var d = new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }

var COUNTER = 'https://visitor-badge.laobi.icu/badge?page_id=m255525.classroombroadcastmonitor';
var standalone = window.matchMedia && matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
var ios = /iphone|ipad|ipod/i.test(navigator.userAgent);

/* ---------- 啟動檔產生器 ---------- */
var EXAMPLE = {ip:'192.168.1.10', names:'第1排-左\n第1排-右', mode:'exe'};
function blank(){ return {ip:'', names:'', mode:'exe'}; }
function norm(g){ g = g || {}; return {ip:String(g.ip || '').trim().slice(0, 40), names:String(g.names || '').slice(0, 2000), mode:g.mode === 'py' ? 'py' : 'exe'}; }
var G = norm(lsJson('gen', blank()));
function save(){ lsSet('gen', JSON.stringify(G)); }

function validIp(ip){ var m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(ip); return !!m && m.slice(1).every(function(x){ return +x <= 255; }); }
// 名稱只留文字、數字、空白、. _ -，避免 .bat 被特殊字元破壞
function cleanName(s){ return String(s).replace(/[^\p{L}\p{N} _.\-]/gu, '').trim().slice(0, 30); }
function names(){ var seen = {}; return G.names.split(/\r?\n/).map(cleanName).filter(function(n){ if(!n || seen[n]) return false; seen[n] = 1; return true; }).slice(0, 60); }
function batFor(name){
  var args = ' --teacher ' + G.ip + (name ? ' --name "' + name + '"' : '');
  var run = G.mode === 'py' ? 'start "" pythonw student.py' + args : 'start "" "ClassroomStudent.exe"' + args;
  return ['@echo off', 'chcp 65001 >nul', 'cd /d "%~dp0"', 'REM 教室廣播監看：學生端啟動檔（教師端 ' + G.ip + '）', run, ''].join('\r\n');
}
function files(){
  if(!validIp(G.ip)) return [];
  var n = names();
  if(!n.length) return [{name:'', file:'連線教師端.bat'}];
  return n.map(function(x){ return {name:x, file:'學生端-' + x + '.bat'}; });
}
function renderGen(){
  $('gIp').value = G.ip; $('gNames').value = G.names; $('gMode').value = G.mode;
  refreshGen();
}
function refreshGen(){
  var st = $('gStatus'), list = $('gList'), f = files(), isEx = G.ip === EXAMPLE.ip && G.names === EXAMPLE.names;
  if(!G.ip){ st.textContent = '待輸入：請先填教師端 IP'; st.className = 'status'; }
  else if(!validIp(G.ip)){ st.textContent = '❌ IP 格式不對，應該像 192.168.1.10'; st.className = 'status bad'; }
  else { st.textContent = '✅ 已產生 ' + f.length + ' 個啟動檔'; st.className = 'status ok'; }
  list.innerHTML = f.length ? f.map(function(x, i){ return '<div class="pc"><b>' + esc(x.file) + '</b>' + (isEx ? '<span class="tag">範例資料</span>' : '') + '<button class="btn alt" data-dl="' + i + '">⬇ 下載</button></div>'; }).join('') +
    '<div class="out" id="gPreview">' + esc(batFor(f[0].name)) + '</div>' : '<p class="small">待輸入</p>';
}
function mdNotes(){
  var f = files();
  return '## 教室廣播監看設定（' + today() + '）\n\n' +
    '- 教師端 IP：' + (validIp(G.ip) ? G.ip : '（待輸入）') + '\n' +
    '- 執行方式：' + (G.mode === 'py' ? 'Python 原始碼' : '下載的 exe') + '\n' +
    '- 學生電腦：' + (f.length ? f.map(function(x){ return x.name || '（用電腦名稱）'; }).join('、') : '（待輸入）') + '\n' +
    '- 連接埠：TCP 50000、UDP 50001（防火牆需允許私人網路）\n' +
    '- 下載頁：https://m255525.github.io/classroom-broadcast-monitor/\n';
}

/* ---------- 最新版本 ---------- */
function showVer(r){
  var el = $('verLine');
  if(r && r.tag){ el.innerHTML = '最新版本：<b>' + esc(r.tag) + '</b>（' + esc(r.date) + ' 發布）・<a href="https://github.com/' + REPO + '/releases">所有版本</a>'; }
  else if(r && r.none){ el.innerHTML = 'exe 版本準備中，可先用 <a href="https://github.com/' + REPO + '">Python 原始碼</a>。'; }
  else el.innerHTML = '<a href="https://github.com/' + REPO + '/releases">查看所有版本</a>';
}
function fetchVer(){
  showVer(lsJson('ver', null));
  fetch('https://api.github.com/repos/' + REPO + '/releases/latest').then(function(r){
    if(r.status === 404) return {none:true};
    return r.json().then(function(j){ return j && j.tag_name ? {tag:j.tag_name, date:String(j.published_at || '').slice(0, 10)} : null; });
  }).then(function(v){ if(v){ lsSet('ver', JSON.stringify(v)); showVer(v); } }).catch(function(){});
}

/* ---------- 彈窗、警語、設定 ---------- */
function openModal(h){ $('modalBox').innerHTML = h; $('modal').classList.add('show'); $('modalBox').scrollTop = 0; var f = $('modalBox').querySelector('button,a,input'); if(f) f.focus(); }
function closeModal(){ $('modal').classList.remove('show'); }
var toastT;
function toast(m){ var o = document.querySelector('.toast'); if(o) o.remove(); var t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = m; document.body.appendChild(t); clearTimeout(toastT); toastT = setTimeout(function(){ t.remove(); }, 3000); }
var WARN_HTML = '<h2>⚠ 使用警語</h2><ul>' +
  '<li>本軟體會把學生電腦的畫面傳給教師端。<b>只能用在你有權管理的電腦</b>（例如自己的教室、公司訓練教室），並須<b>事先告知使用者</b>畫面會被看到。未經同意監看他人電腦，可能違反《個人資料保護法》或其他法規，相關規定以主管機關公告為準。</li>' +
  '<li>學生端右下角會一直顯示「畫面分享中」，請勿修改程式把它隱藏，用來暗中監看。</li>' +
  '<li>畫面在區域網路內以<b>未加密</b>方式傳送，只適合在信任的內部網路使用，不要用在公共 Wi-Fi 或開放到網際網路。</li>' +
  '<li>本軟體以 MIT 授權免費提供，「現況提供、不負任何保證」；因使用造成的資料遺失、設備或法律問題，作者不負責任。</li>' +
  '<li>程式沒有付費的數位簽章，Windows 或防毒軟體可能跳出警告、甚至誤判隔離；請只從本頁或官方 GitHub 下載，不要使用來路不明的版本。</li>' +
  '<li>本頁的啟動檔產生器設定只存在這台裝置的瀏覽器，不會上傳；範例的 IP 與電腦名稱是虛構的。</li>' +
  '<li>本工具為非官方工具，與 Microsoft Windows、Apple macOS、Python Software Foundation、GitHub 等無隸屬或合作關係；這些名稱為其所有者的商標。</li></ul>';
function showWarn(){ openModal(WARN_HTML + '<div class="vstack"><button class="btn" data-act="close">我知道了</button></div>'); }
function sec(id, title, val, body){ return '<details class="set-sec" data-sec="' + id + '"><summary><span class="sst">' + title + '</span><span class="ssv">' + esc(val) + '</span></summary><div class="set-body">' + body + '</div></details>'; }
function openSettings(){
  var xl = lsGet('fsize') === 'xl';
  openModal('<div class="bar"><h2 style="flex:1 1 0">⚙ 常用設定</h2><button class="ibtn" data-act="foldall">全部展開／收合</button></div>' +
    sec('data', '資料', '只存在這台裝置', '<p class="small">啟動檔產生器的設定只存在這台瀏覽器。換電腦前先下載備份檔，再到新裝置還原。</p><div class="vstack"><button class="btn" data-act="backup">下載備份檔</button><button class="btn alt" data-act="restore">從備份檔還原</button><button class="btn red" data-act="wipe">清除全部資料</button></div><input type="file" id="restoreFile" accept=".json,application/json" hidden>') +
    sec('view', '顯示', xl ? '大字' : '標準字', '<div class="vstack"><button class="btn' + (xl ? ' alt' : '') + '" data-fontsize="m">標準字</button><button class="btn' + (xl ? '' : ' alt') + '" data-fontsize="xl">大字</button></div>') +
    sec('about', '關於本工具', '', '<p>👤 創作者 Mark Tsai（蔡豐全）<br><a href="manual.html#creator">創作者資料與聯絡方式</a></p><div class="vstack"><a class="btn alt" href="manual.html">📖 操作手冊</a><button class="btn alt" data-act="warn">⚠ 使用警語</button><a class="btn alt" href="https://github.com/' + REPO + '">💾 GitHub 原始碼（MIT 授權）</a>' +
      (standalone ? '' : '<button class="btn alt" data-act="install">📲 加入主畫面</button>') + '</div><p class="small" style="margin-top:.5rem">訪客數 <img src="' + COUNTER + '" alt="訪客次數" height="20" loading="lazy" style="vertical-align:middle"></p>') +
    '<div class="vstack"><button class="btn" data-act="close">關閉</button></div>');
  var open = lsJson('fold', []);
  document.querySelectorAll('.set-sec').forEach(function(d){ d.open = open.indexOf(d.dataset.sec) >= 0; d.addEventListener('toggle', saveFold); });
  $('restoreFile').addEventListener('change', restoreFile);
}
function saveFold(){ var o = []; document.querySelectorAll('.set-sec').forEach(function(d){ if(d.open) o.push(d.dataset.sec); }); lsSet('fold', JSON.stringify(o)); }
function applyView(){ document.documentElement.dataset.fsize = lsGet('fsize') === 'xl' ? 'xl' : 'm'; }

/* ---------- 檔案 ---------- */
function download(name, text, type){ var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], {type:type})); a.download = name; document.body.appendChild(a); a.click(); setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 500); }
function restoreFile(ev){
  var f = ev.target.files[0]; if(!f) return;
  var rd = new FileReader();
  rd.onload = function(){
    try{ var j = JSON.parse(rd.result); if(j.app !== APP || !j.gen) throw 0; G = norm(j.gen); save(); closeModal(); renderGen(); toast('已還原備份'); }
    catch(e){ toast('這不是教室廣播監看的備份檔'); }
  };
  rd.readAsText(f);
}
function copyText(t, msg){
  function fb(){ var ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select(); try{ document.execCommand('copy'); toast(msg); }catch(e){ toast('複製失敗，請手動選取'); } ta.remove(); }
  if(navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(function(){ toast(msg); }, fb); else fb();
}

/* ---------- 事件 ---------- */
var ACT = {
  settings:openSettings, close:closeModal, warn:showWarn,
  foldall:function(){ var d = document.querySelectorAll('.set-sec'), any = Array.prototype.some.call(d, function(x){ return !x.open; }); d.forEach(function(x){ x.open = any; }); saveFold(); },
  example:function(){ G = norm(EXAMPLE); save(); renderGen(); toast('已套用範例（IP 與名稱是虛構的，請改成你的）'); },
  clearGen:function(){ G = blank(); save(); renderGen(); },
  copyMd:function(){ copyText(mdNotes(), '已複製教室設定（Markdown）'); },
  backup:function(){ download('教室廣播監看備份-' + today() + '.json', JSON.stringify({app:APP, v:1, saved:new Date().toISOString(), gen:G}, null, 1), 'application/json'); },
  restore:function(){ $('restoreFile').click(); },
  wipe:function(){ openModal('<h2>清除全部資料？</h2><p>這台裝置上的產生器設定會刪掉，無法復原。建議先下載備份檔。</p><div class="vstack"><button class="btn red" data-act="wipeYes">確定清除</button><button class="btn alt" data-act="close">取消</button></div>'); },
  wipeYes:function(){ lsDel('gen'); G = blank(); closeModal(); renderGen(); toast('已清除'); },
  install:function(){
    var m = ios ? '請按 Safari 下方的「分享」圖示，選「加入主畫面」。' : '請按瀏覽器網址列右側的安裝圖示，或右上角選單的「安裝應用程式／加到主畫面」。';
    if(window._dp){ window._dp.prompt(); window._dp.userChoice.then(function(){ window._dp = null; }); }
    else openModal('<h2>📲 加入主畫面</h2><p>' + m + '</p><div class="vstack"><button class="btn" data-act="close">知道了</button></div>');
  }
};
document.addEventListener('click', function(ev){
  var el = ev.target.closest('[data-act],[data-fontsize],[data-dl]');
  if(!el){ if(ev.target.id === 'modal') closeModal(); return; }
  var ds = el.dataset;
  if(ds.act){ if(el.tagName === 'A') ev.preventDefault(); if(ACT[ds.act]) ACT[ds.act](); return; }
  if(ds.fontsize){ lsSet('fsize', ds.fontsize); applyView(); openSettings(); return; }
  if(ds.dl != null){ var f = files()[+ds.dl]; if(f){ download(f.file, batFor(f.name), 'text/plain'); toast('已下載 ' + f.file + '，放進學生端資料夾（和 ClassroomStudent.exe 同一層）後雙擊'); } return; }
});
document.addEventListener('input', function(ev){ var k = ev.target.dataset.g; if(!k) return; G[k] = ev.target.value; G = norm(G); save(); refreshGen(); });
document.addEventListener('keydown', function(e){ if(e.key === 'Escape' && $('modal').classList.contains('show')) closeModal(); });

/* ---------- 跑馬燈（工作區共用公告，不可關） ---------- */
function initMarquee(){
  var URL_ = "https://script.google.com/macros/s/AKfycbwKX0DNNbY8y4nf90BFTHtxgfqJcHHcZasRrgycl4QAe52_hkjMWSkYk4xOsqU-JPCROw/exec";
  var REFRESH = 20 * 60 * 1000, bar = $('marqueeBar'), track = $('marqueeTrack'), lastKey = null;
  function appendText(c, text){ var re = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, li = 0, m; while((m = re.exec(text))){ if(m.index > li) c.appendChild(document.createTextNode(text.slice(li, m.index))); var a = document.createElement('a'); a.href = m[2]; a.textContent = m[1]; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.style.color = 'inherit'; a.style.textDecoration = 'underline'; c.appendChild(a); li = re.lastIndex; } if(li < text.length) c.appendChild(document.createTextNode(text.slice(li))); }
  function renderM(items){
    if(!items || !items.length) return;
    var k = JSON.stringify(items); if(k === lastKey) return; lastKey = k; track.innerHTML = '';
    var fr = document.createDocumentFragment();
    function pass(){ items.forEach(function(it, i){ if(i > 0) fr.appendChild(document.createTextNode('　★　')); appendText(fr, String(it)); }); }
    pass(); fr.appendChild(document.createTextNode('　★　')); pass(); track.appendChild(fr);
    bar.classList.add('show'); document.body.classList.add('has-marquee');
    track.style.animationDuration = Math.max(track.scrollWidth / 2 / 90, 10) + 's';
  }
  function fetchM(){ fetch(URL_, {method:'POST', body:JSON.stringify({serial:''})}).then(function(r){ return r.json(); }).then(function(d){ if(d && Array.isArray(d.marquee) && d.marquee.length){ lsSet('marquee', JSON.stringify(d.marquee)); renderM(d.marquee); } }).catch(function(){}); }
  renderM(lsJson('marquee', [])); fetchM(); setInterval(fetchM, REFRESH);
}

/* ---------- 啟動 ---------- */
window.addEventListener('beforeinstallprompt', function(e){ e.preventDefault(); window._dp = e; });
if('serviceWorker' in navigator && location.protocol !== 'file:') navigator.serviceWorker.register('service-worker.js').catch(function(){});
// 從手冊或別處連到 #mac 時，自動展開 Mac 版區塊
function openHashBox(){ var d = location.hash === '#mac' && $('mac'); if(d){ d.open = true; d.scrollIntoView(); } }
window.addEventListener('hashchange', openHashBox);
if(standalone) $('aboutInstall').hidden = true;
applyView(); renderGen(); fetchVer(); initMarquee(); openHashBox();
if(!lsGet('warnSeen')){ lsSet('warnSeen', '1'); showWarn(); }
window._tool = {files:files, batFor:batFor, get G(){ return G; }, validIp:validIp, cleanName:cleanName, mdNotes:mdNotes};
})();
