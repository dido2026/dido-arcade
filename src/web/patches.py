# 针对单款游戏的补订（改的是打包副本，资料库原页面不动）
import os, re

PATCHES = {}
REGEX = {}

# ---------------- 挑战数独：强制浅色底 ----------------
# 游戏自带 prefers-color-scheme:dark 的深色皮肤，手机开深色模式时整页变墨黑。
# 这里把深色分支覆盖成浅色（暖白），跟大厅的奶油底顺色。
SUDOKU_LIGHT = (
    '@media (prefers-color-scheme:dark){:root{'
    '--bg:#FAF7F1;--card:#FFFFFF;--ink:#2b3440;--sub:#7d8896;--line:#ded9cd;'
    '--strong:#3a4655;--accent:#d9704c;--accent-soft:#fbe9e1;--sel:#f6d9c9;'
    '--peer:#edf0f2;--same:#f6e7d8;--wrong:#d64545;--given:#2b3440;--num:#1668e8;'
    '--pad-soft:#e6effd;--answer:#2e8b6b}}'
    ':root{color-scheme:light}'
)

# ---------------- 三国华容道：顶部改版 ----------------
# 1) 「三国华容道」移到右上角（左上角本来被大厅按钮压着）
# 2) 「第X阵」牌子从右上角移到阵名左边，阵名仍在正中
SANGUO_CSS = (
    # 原游戏在 @media(max-width:360px) 里把副标题直接 display:none，很多手机正好 360dp，
    # 结果「关羽义释曹操」整段消失。这里恢复显示并稍微加深，只有横屏（高度很矮）才隐藏。
    '.brand-sub{display:block;color:#8a6f4a;line-height:1.15;margin-bottom:1px;'
    'font-size:clamp(9.5px,1.35vh,11.5px);letter-spacing:.06em}'
    '@media(max-height:560px){.brand-sub{display:none}}'
    # 竖排两行、右对齐：副标题在上，标题在下（column-reverse 把后一个元素翻到上面）
    '.topbar{flex-direction:column-reverse;align-items:flex-end;'
    'justify-content:flex-start;text-align:right;gap:0}'
    '.lv-line{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);'
    'align-items:center;gap:clamp(4px,1.2vw,8px)}'
    '.lv-line .lv-name{grid-column:2;justify-self:center}'
    '.lv-line .chip{grid-column:1;justify-self:end;min-width:0;'
    'display:inline-flex;align-items:center;white-space:nowrap;'
    'font-size:clamp(9px,1.2vh,10.5px);letter-spacing:.01em;color:#8a6526;'
    'border:1px solid rgba(138,101,38,.34);border-radius:999px;padding:2px 7px;'
    'background:rgba(255,251,239,.62);box-shadow:0 1px 0 rgba(255,252,240,.8) inset}'
    '.lv-line .chip .c-note{font-style:normal;margin-left:4px;padding-left:5px;'
    'border-left:1px solid rgba(138,101,38,.3);color:#a5502f;letter-spacing:.04em}'
    '@media(max-width:360px){.lv-line .chip{font-size:9px;padding:2px 5px;letter-spacing:0}}'
)



# ---------------- 舒尔特方格：给左上角大厅按钮让位 ----------------
# 首页「注意力训练」原来钉在左上（left:24/top:27），正被大厅按钮压着 -> 下移一行
# 棋盘页整块内容（顶栏 + 棋盘 + HUD）下移一行，按钮在上方独占一行
SCHULTE_CSS = (
    '.corner{top:57px}'
    '#game.on{padding-top:52px}'
)

# ---------------- 魔方工坊：标题居中 ----------------
# 左上角本来被大厅按钮压着，把品牌标题挪到顶栏正中，右上角音效/帮助靠右
CUBE_CSS = (
    ".topbar{position:relative}"
    ".brand{position:absolute;left:50%;transform:translateX(-50%);justify-content:center;white-space:nowrap}"
    ".top-actions{margin-left:auto}"
)

# ---------------- 霓虹打砖块：HUD 分数行右移 ----------------
# 左上角 SCORE 被大厅按钮压住 -> 分数块整体右移，按钮独占最左端
BRICKS_CSS = (
    '.score-wrap{margin-left:84px}'
)

# 24 点棋盘界面顶部那张模式牌（经典 / 纯数字牌 / 1～10）：
# 标题放大 + 换成游戏自带的手写体 KuaiLe（子集 76 字，已含所需全部汉字，不再另嵌字体）
# 首页两张入口卡不动，保持上一版原样
MODE_TITLE_CSS = (
    '.mb-name{display:block;margin-top:5px;'
    'font-family:KuaiLe,system-ui,sans-serif;font-weight:400;'
    'font-size:clamp(26px,7.2vw,30px);line-height:1.1;'
    'letter-spacing:.02em;text-indent:.02em}'
    '.mb-tag{font-family:KuaiLe,system-ui,sans-serif;font-weight:400;'
    'font-size:11.5px;letter-spacing:.1em;text-indent:.1em;'
    'padding:4px 10px 4px 11px;border-radius:8px}'
    '.mb-range{font-size:12.5px;margin-top:2px}'
    '.game-head{gap:10px}'
)

# ---------------- 速算 24 点：首页一屏不滚动 + 顶部避开大厅按钮 ----------------
PATCHES["g24"] = [
    # 高度锁成视口（dvh），首页就是一版；overflow:hidden 只作用在 .home，
    # 不碰 html/body，游戏界面该滚还是能滚
    (".home{justify-content:center;gap:clamp(13px,1.8vh,20px);min-height:100vh;min-height:100dvh;padding-top:26px;padding-bottom:22px}",
     ".home{justify-content:center;gap:clamp(8px,1.4vh,17px);height:100vh;height:100dvh;min-height:0;"
     "padding-top:54px;padding-bottom:calc(14px + env(safe-area-inset-bottom));overflow:hidden}"),
    (".hero{position:relative;z-index:1;text-align:center;padding-top:13px}",
     ".hero{position:relative;z-index:1;text-align:center;padding-top:4px}"),
]

# ---------------- 挑战数独 ----------------
PATCHES["sudoku"] = [
    ("h1{font-size:20px;margin:0 0 5px;letter-spacing:.5px}",
     "h1{font-size:20px;margin:0 0 5px;letter-spacing:.5px;text-align:center}"),
]

# ---------------- 三国华容道：顶部元素对调 ----------------
REGEX["sanguo"] = [
    # ① 右上角的「第X阵」牌子从 topbar 里摘掉（挪到阵名左边）
    (r'\s*<div[^>]*class="chip" id="chapterText"[^>]*>.*?</div>', ''),
    # ② 阵名牌挂到阵名前，与阵名同一行
    (r'(<div[^>]*class="lv-banner">)\s*(<div[^>]*class="lv-name" id="lvName">.*?</div>)',
     r'\1\n    <div class="lv-line"><span class="chip" id="chapterText">第一阵</span>'
     r'\n    \2</div>'),
]
PATCHES["sanguo"] = [
    # ③ 第七阵标「经典」、第九阵标「挑战」（其余阵只写第X阵）
    ("$('chapterText').textContent='第 '+['一','二','三','四','五','六','七','八','九'][li]+' 阵'"
     "+(L.tutorial?' · 演习':'');",
     "var _note=li===6?'经典':(li===8?'挑战':'');\n"
     "  $('chapterText').innerHTML='第'+['一','二','三','四','五','六','七','八','九'][li]+'阵'+\n"
     "    (_note?'<i class=\"c-note\">'+_note+'</i>':'')+(L.tutorial?' · 演习':'');"),
]

# ---------------- 数字华容道 ----------------
PATCHES["numhuarong"] = [
    # 顶栏回到文档流，整体下移，避开左上角大厅按钮
    ("#app{position:relative;z-index:1;height:100%;display:flex;flex-direction:column;align-items:center;\n  justify-content:safe center;padding:16px 16px 22px;overflow-y:auto;margin:0 auto}",
     "#app{position:relative;z-index:1;height:100%;display:flex;flex-direction:column;align-items:center;\n  justify-content:flex-start;padding:52px 16px 20px;overflow:hidden;margin:0 auto}"),
    (".in-game .topbar{position:absolute;top:14px;left:16px;right:16px;width:auto;margin:0}",
     ".in-game .topbar{position:static;margin:0 16px 4px;width:auto}"),
    ("#menu{display:flex;flex-direction:column;align-items:center;gap:14px;margin-top:12px;width:100%}",
     "#menu{display:flex;flex-direction:column;align-items:center;gap:16px;margin-top:0;width:100%}"),
    # 六张关卡卡排成 3×2，7/8 也有迷你棋盘
    (".cards{display:flex;gap:8px;width:100%;margin-top:6px}",
     ".cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;width:100%;margin-top:2px}"),
    (".mini{display:grid;gap:2px;width:96px;height:96px;margin:0 auto 9px}",
     ".mini{display:grid;gap:1.5px;width:86px;height:86px;margin:0 auto 7px}"),
    (".mini{width:104px;height:104px}", ".mini{width:86px;height:86px}"),
    (".card{flex:1;min-width:0;background:var(--card);border:3px solid var(--line);border-radius:20px;\n  padding:13px 6px 12px;",
     ".card{min-width:0;background:var(--card);border:3px solid var(--line);border-radius:16px;\n  padding:9px 5px 9px;"),
    (".card .sz{font-size:18px;font-weight:900;letter-spacing:.02em}",
     ".card .sz{font-size:15px;font-weight:900;letter-spacing:.02em}"),
    (".card .lv{font-size:10.5px;color:var(--dim);font-weight:800;margin-top:4px;white-space:nowrap}",
     ".card .lv{font-size:9.5px;color:var(--dim);font-weight:800;margin-top:3px;white-space:nowrap;"
     "display:flex;align-items:center;justify-content:center;gap:3px}"),
    (".card .lv span{color:var(--c3);font-size:9px;letter-spacing:-.5px;margin-left:2px}",
     ".card .lv span{color:var(--c3);font-size:8px;letter-spacing:-1px;margin-left:0}"),
    (".card{padding:11px 5px}", ".card{padding:8px 4px}"),
    (".card{flex:1 1 calc(50% - 4px)}", ".card{min-width:0}"),
    # 迷你棋盘格字号：补上 7/8 阶
    ("const MINIFS={3:16,4:13,5:10,6:8.5};",
     "const MINIFS={3:14.5,4:11.5,5:9,6:7.4,7:6.2,8:5.3};"),
    # 六张卡：3~8 全部带棋盘缩略图，去掉纯文字入口
    ("""  $('#cards').innerHTML=[3,4,5,6].map(n=>{""",
     """  $('#cards').innerHTML=[3,4,5,6,7,8].map(n=>{"""),
    ("""      <div class="lv">${L}<span>${'★'.repeat(s)}${'☆'.repeat(4-s)}</span></div></div>`}).join('');
  // 7×7 / 8×8：不画棋盘，只有两个按钮入口
  $('#more').innerHTML=[7,8].map(n=>{
    const[L,s]=LEVELS[n];
    return `<button class="alt pick ${n===selectedN?'on':''}" data-n="${n}"><b>${n} × ${n}</b>`+
      `<small>${L}<i>${'★'.repeat(s)}${'☆'.repeat(6-s)}</i></small></button>`;
  }).join('');""",
     """      <div class="lv">${L}<span>${'★'.repeat(s)}${'☆'.repeat(6-s)}</span></div></div>`}).join('');
  $('#more').innerHTML='';"""),
]


EXTRA_CSS = {
    # 矮屏下 dvh 比 iframe 视口略高，锁死滚动，首页就是一版
    # 竖屏锁成一版；横屏内容比视口高，放开滚动（且顶部对齐，不上下各切一半）
    # 光斑改成 fixed：.home 锁滚动后必须裁内容，而光斑本来就要漫出边界，
    # 裁在容器边界上会在左右各留一条竖线，改成相对视口定位就裁在屏幕外
    "g24": MODE_TITLE_CSS +
           ".blob,.dot{position:fixed}"
           # 对局界面：顶部对齐（不再垂直居中留出大片上空）+ 压紧间距，
           # 棋盘宽度按剩余高度反算，矮屏自动缩牌，做到一屏不用滑
           "#game{justify-content:flex-start;padding:10px 0 8px;gap:clamp(6px,1.5vh,15px)}"
           ".top{padding-top:52px}"
           ".game-head{margin:0}"
           ".board{padding:8px;gap:8px}"
           ".grid{gap:8px;width:min(100%,max(220px,calc(100dvh - 426px)));margin:0 auto}"
           "@media (max-height:730px){"
           ".card .v{font-size:clamp(28px,9.4vw,48px)}"
           ".card .v.sm{font-size:clamp(22px,7.2vw,36px)}"
           "}"
           "@media (orientation:landscape){"
           ".home{height:auto;min-height:0;justify-content:flex-start;overflow:visible;"
           "padding-top:56px;padding-bottom:28px}"
           "body{align-items:flex-start}"
           "}"
           # 矮屏再压一档，保证四个花色不被裁
           "@media (max-height:730px) and (orientation:portrait){"
           ".home{padding-top:54px;gap:clamp(7px,1.25vh,14px)}"
           ".howto{padding:12px 14px 11px}"
           ".howto p{font-size:11px;line-height:1.62;margin-bottom:7px}"
           ".howto h2{margin-bottom:8px}"
           ".howto .note{margin-top:8px;padding-top:8px;font-size:10px;line-height:1.55}"
           ".suits{font-size:18px;margin-top:0}"
           "}"
           # 极矮屏（≤600px）宁可允许滚动，也不把底部内容切掉
           "@media (max-height:600px) and (orientation:portrait){"
           ".home{height:auto;min-height:0;overflow:visible;justify-content:flex-start}"
           "}",
    # 扫雷：标题紧贴大厅按钮，下移一点并让出底部空间
    "minesweeper": ".top{margin-top:14px}.app{padding-bottom:2px}",
    "sudoku": SUDOKU_LIGHT,
    "sanguo": SANGUO_CSS,
    "schulte": SCHULTE_CSS,
    "bricks": BRICKS_CSS,
    "cube": CUBE_CSS,
}


def apply(html, gid):
    if gid in EXTRA_CSS:
        html = html.replace("</head>", "<style>" + EXTRA_CSS[gid] + "</style></head>", 1)
    for pat, rep in REGEX.get(gid, []):
        html, n = re.subn(pat, rep, html, count=1, flags=re.S)
        if n != 1:
            raise SystemExit(f"[regex miss] {gid}: {pat[:70]!r}")
    for old, new in PATCHES.get(gid, []):
        if old not in html:
            raise SystemExit(f"[patch miss] {gid}: {old[:70]!r}")
        html = html.replace(old, new, 1)
    return html
