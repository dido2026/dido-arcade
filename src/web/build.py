#!/usr/bin/env python3
# 生成「地豆条游戏屋」合集：首页 + 六款游戏（base64 内联 + iframe srcdoc 隔离）
import re, base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patches

SRC_TEMPLATE = '/workspace/地豆条游戏屋_首页.html'
SRC_DIR = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d83-604b05bb6000/probe'
OUT = '/workspace/地豆条游戏屋.html'

GAMES = [
    ("g24",         "思维训练速算24点.html"),
    ("coffee2048",  "玩转咖啡2048.html"),
    ("sudoku",      "挑战数独-v3.html"),
    ("numhuarong",  "数字华容道.html"),
    ("sanguo",      "三国华容道.html"),
    ("minesweeper", "扫雷.html"),
    ("schulte",     "舒尔特方格.html"),
    ("bricks",      "霓虹打砖块.html"),
    ("hanoi",       "递归游戏汉诺塔.html"),
    ("candy",       "糖果方块.html"),
    ("superad",     "超级冒险.html"),
    ("cube",        "魔方工坊.html"),
    ("onestroke",   "数字一笔画.html"),
    ("hidefind",    "藏哪了.html"),
    ("match3",      "消消乐.html"),
    ("gomoku",      "五子棋.html"),
    ("snake",       "贪吃蛇.html"),
    ("spotdiff",    "找不同.html"),
    ("bubble",      "泡泡龙.html"),
    ("water",       "倒水.html"),
]

SHIM = (
    '<script>(function(){var P="dido:%s:",mm=null;'
    'function memStore(){var mem={};return{getItem:function(k){return k in mem?mem[k]:null},'
    'setItem:function(k,v){mem[k]=String(v)},removeItem:function(k){delete mem[k]},'
    'clear:function(){mem={}},key:function(i){return Object.keys(mem)[i]||null},'
    'get length(){return Object.keys(mem).length}}}'
    'try{var r=window.localStorage;r.getItem("__probe__");'
    'var w={getItem:function(k){return r.getItem(P+k)},'
    'setItem:function(k,v){r.setItem(P+k,v)},'
    'removeItem:function(k){r.removeItem(P+k)},'
    'clear:function(){for(var i=r.length-1;i>=0;i--){var k=r.key(i);if(k&&k.indexOf(P)===0)r.removeItem(k)}},'
    'key:function(i){return r.key(i)},get length(){return r.length}};'
    'Object.defineProperty(window,"localStorage",{configurable:true,get:function(){return w}})}'
    'catch(e){if(!mm)mm=memStore();try{Object.defineProperty(window,"localStorage",{configurable:true,get:function(){return mm}})}catch(e2){}}'
    '})();</script>'
)


def clean(html, ns):
    # 1. 去掉平台注入脚本（离开 workbuddy 域名后必然 404）
    html = re.sub(r'<script[^>]*src="/page/page_comm/inject\.js"[^>]*>\s*</script>', '', html)
    # 2. 去掉编辑器用的定位属性
    html = re.sub(r'\sdata-page-node-id="[^"]*"', '', html)
    # 3. 全局唯一前缀，给存档加命名空间（head 开头插入，早于所有脚本）
    html = re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + SHIM % ns, html, count=1)
    return html


data = {}
for gid, fn in GAMES:
    raw = open(os.path.join(SRC_DIR, fn), encoding='utf-8').read()
    raw = patches.apply(raw, gid)
    cooked = clean(raw, gid)
    assert 'inject.js' not in cooked, gid
    assert 'data-page-node-id' not in cooked, gid
    data[gid] = base64.b64encode(cooked.encode('utf-8')).decode('ascii')
    print(f'{gid:12s} {len(raw):>7,} -> {len(data[gid]):>7,} b64')

tpl = open(SRC_TEMPLATE, encoding='utf-8').read()

# ---------- 1. 播放器样式 ----------
PLAYER_CSS = """
  /* ===== 游戏播放器 ===== */
  .player{
    position:fixed;inset:0;z-index:100;
    background:#FFF6EC;
    opacity:0;visibility:hidden;
    transition:opacity .2s ease, visibility .2s;
  }
  .player.on{opacity:1;visibility:visible}
  .player iframe{width:100%;height:100%;border:0;display:block;background:#FFF6EC}
  body.playing .tile svg, body.playing .bulbs{animation-play-state:paused}

  .back{
    position:fixed;z-index:101;
    left:11px;top:calc(11px + env(safe-area-inset-top));
    display:none;align-items:center;gap:3px;
    height:36px;padding:0 13px 0 9px;
    border:0;border-radius:999px;
    background:rgba(255,252,246,.9);
    -webkit-backdrop-filter:blur(12px) saturate(1.4);backdrop-filter:blur(12px) saturate(1.4);
    box-shadow:0 6px 18px -6px rgba(70,35,20,.4), inset 0 0 0 1px rgba(255,255,255,.9);
    color:#5C3A2B;cursor:pointer;
    font-family:"KuaiLe",system-ui,sans-serif;font-size:12.5px;letter-spacing:.4px;
    transition:opacity .28s ease, transform .18s ease;
  }
  .back.on{display:flex}
  .back.dim{opacity:.24}
  /* 新接入的三款：位置固定左上，按钮保持常亮（旧六款维持原淡化行为） */
  .back.stay, .back.stay.dim{opacity:.92}
  .back:active{transform:scale(.94);opacity:1}
  @media (hover:hover){ .back:hover{opacity:1} }
"""
tpl = tpl.replace('</style>', PLAYER_CSS + '</style>', 1)

# ---------- 2. 播放器 DOM ----------
PLAYER_DOM = """
<div class="player" id="player">
  <iframe id="frame" title="游戏" allow="fullscreen; autoplay; clipboard-write; gamepad"></iframe>
</div>
<button class="back" id="back" type="button" aria-label="返回大厅">
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
       stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
    <path d="M14.5 5.5 8 12l6.5 6.5"/>
  </svg>大厅
</button>
"""
tpl = tpl.replace('</div>\n\n<script>', '</div>\n' + PLAYER_DOM + '\n<script>', 1)

# ---------- 3. 游戏数据（必须在主脚本之前） ----------
DATA_JS = '<script>window.GAME_DATA=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';</script>\n'
tpl = tpl.replace('<script>\n/* 游戏清单', DATA_JS + '<script>\n/* 游戏清单', 1)

# ---------- 4. 点击卡片进入游戏 ----------
OLD_CLICK = """grid.addEventListener("click", (e) => {
  const el = e.target.closest(".game");
  if (!el || el.classList.contains("soon")) return;
  el.animate([{ transform: "scale(1)" }, { transform: "scale(.94)" }, { transform: "scale(1)" }],
             { duration: 260, easing: "ease-out" });
});"""

NEW_CLICK = """/* ===== 进入 / 退出游戏 ===== */
const player = document.getElementById("player");
const frame  = document.getElementById("frame");
const back   = document.getElementById("back");
let cur = null, dimTimer = null, pushed = false;

function b64ToText(b64) {
  const bin = atob(b64), n = bin.length;
  const bytes = new Uint8Array(n);
  for (let i = 0; i < n; i++) bytes[i] = bin.charCodeAt(i);
  return new TextDecoder("utf-8").decode(bytes);
}

function dimBack() {
  clearTimeout(dimTimer);
  back.classList.remove("dim");
  dimTimer = setTimeout(() => back.classList.add("dim"), 2000);
}

function openGame(id) {
  const blob = (window.GAME_DATA || {})[id];
  if (!blob) return;
  cur = id;
  const meta = GAMES.find((g) => g.id === id);
  back.classList.toggle("stay", !!(meta && meta.fit));
  frame.srcdoc = b64ToText(blob);
  player.classList.add("on");
  back.classList.add("on");
  document.body.classList.add("playing");
  dimBack();
  pushed = false;
  try { history.pushState({ game: id }, ""); pushed = true; } catch (e) {}
  setTimeout(() => { try { frame.focus(); frame.contentWindow.focus(); } catch (e) {} }, 90);
}

function closeGame() {
  if (!cur) return;
  cur = null;
  player.classList.remove("on");
  back.classList.remove("on", "stay");
  document.body.classList.remove("playing");
  clearTimeout(dimTimer);
  setTimeout(() => { if (!cur) frame.srcdoc = "<!DOCTYPE html><title></title>"; }, 260);
}

back.addEventListener("click", () => {
  if (pushed) { pushed = false; history.back(); }
  else closeGame();
});

window.addEventListener("popstate", () => {
  pushed = false;
  if (cur) closeGame();
});

grid.addEventListener("click", (e) => {
  const el = e.target.closest(".game");
  if (!el || el.classList.contains("soon")) return;
  el.animate([{ transform: "scale(1)" }, { transform: "scale(.94)" }, { transform: "scale(1)" }],
             { duration: 260, easing: "ease-out" });
  const id = el.dataset.id;
  setTimeout(() => openGame(id), 80);
});"""

assert OLD_CLICK in tpl
tpl = tpl.replace(OLD_CLICK, NEW_CLICK, 1)

# ---------- 版本号（改版本只改这里和 AndroidManifest） ----------
VER_CODE = '24'
VER_NAME = '4.1'
assert '__VER_CODE__' in tpl and '__VER_NAME__' in tpl
tpl = tpl.replace('__VER_CODE__', VER_CODE).replace('__VER_NAME__', VER_NAME)

open(OUT, 'w', encoding='utf-8').write(tpl)
print(f'\nwritten {OUT}  {os.path.getsize(OUT)/1024:.0f} KB  v{VER_NAME} ({VER_CODE})')
