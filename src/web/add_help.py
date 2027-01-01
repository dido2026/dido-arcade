#!/usr/bin/env python3
# 给 v4.0 新增的八款游戏补上「玩法说明」：标题栏右侧小按钮 + 居中说明卡
import re, os

SRC = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d83-604b05bb6000/probe'

CSS = """
  /* ---------- 玩法说明 ---------- */
  .hd{position:relative}
  .ghelp{position:absolute;right:14px;top:calc(env(safe-area-inset-top) + 32px);transform:translateY(-50%);
    border:0;cursor:pointer;font-family:inherit;font-size:12px;font-weight:800;letter-spacing:.06em;
    color:#7A5A45;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.94);
    box-shadow:0 3px 0 rgba(180,140,110,.16),0 8px 16px -9px rgba(150,90,50,.4);
    transition:transform .12s ease}
  .ghelp:active{transform:translateY(-50%) scale(.94)}
  .gmask{position:fixed;inset:0;z-index:50;display:none;place-items:center;padding:26px;
    background:rgba(74,46,36,.34);-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}
  .gmask.on{display:grid}
  .gcard{width:min(330px,100%);max-height:84vh;overflow:auto;background:#FFFDF9;border-radius:26px;
    padding:22px 22px 18px;box-shadow:0 24px 50px -22px rgba(80,45,30,.55),inset 0 0 0 1px rgba(255,255,255,.9);
    animation:gpop .24s cubic-bezier(.2,.9,.3,1.3)}
  @keyframes gpop{from{transform:scale(.9);opacity:0}to{transform:none;opacity:1}}
  .gcard h2{margin:0 0 12px;font-size:17px;font-weight:800;letter-spacing:.06em;color:#4A2E24;text-align:center}
  .grules{margin:0;padding:0;list-style:none;font-size:13.5px;line-height:1.72;color:#6B5040}
  .grules li{position:relative;padding-left:18px;margin-bottom:8px}
  .grules li::before{content:"";position:absolute;left:2px;top:.6em;width:7px;height:7px;border-radius:50%;
    background:#FFB3D1;box-shadow:0 0 0 2px rgba(255,179,209,.28)}
  .grules li:nth-child(2)::before{background:#FFD45E;box-shadow:0 0 0 2px rgba(255,212,94,.28)}
  .grules li:nth-child(3)::before{background:#86E0B8;box-shadow:0 0 0 2px rgba(134,224,184,.28)}
  .grules li:nth-child(4)::before{background:#9FD3FF;box-shadow:0 0 0 2px rgba(159,211,255,.28)}
  .gok{display:block;width:100%;margin-top:14px;border:0;cursor:pointer;font-family:inherit;
    font-weight:800;font-size:15px;letter-spacing:.04em;color:#fff;padding:12px;border-radius:999px;
    background:linear-gradient(180deg,#FFC49B,#F2703A);
    box-shadow:inset 0 2px 0 rgba(255,255,255,.45),inset 0 -3px 0 rgba(190,80,30,.22),0 8px 16px -8px rgba(242,112,58,.6)}
  .gok:active{transform:scale(.97)}
"""

RULES = {
    "数字一笔画": [
        "从「1」号圆点按住不放，按 1 → 2 → 3 … 的顺序依次拖到最后一个点，全部连完就过关。",
        "只有碰到下一个数字才会接上，到处乱划不算数。",
        "中途松手就要从 1 重新开始，所以尽量一口气拖到底。",
        "顶部「简单 / 普通 / 困难」分别是 5 / 8 / 11 个点，点越多路线越绕。",
    ],
    "藏哪了": [
        "先看清星星藏在哪只杯子下面。",
        "杯子会快速换位，眼睛盯紧它，停稳后点你认为藏着星星的那只。",
        "猜中直接进下一关，猜错会亮出星星的位置，再挑战一局。",
        "关卡越往后杯子越多、换位越快，最多 5 只杯子。",
    ],
    "消消乐": [
        "点两个相邻的果冻交换位置，横排或竖排连成 3 个以上同色就会消除。",
        "消除后上方的果冻会落下，可能连续连锁，一次消得越多得分越高。",
        "没有可消除的组合时会自动洗牌；卡住了点「提示」，会闪光标出能换的一对。",
        "不限制步数，慢慢想，最高分会自动保存。",
    ],
    "五子棋": [
        "15 × 15 棋盘，黑子先行，双方轮流在交叉点落子。",
        "先横、竖或斜向连成 5 子的一方获胜，棋盘下满算平局。",
        "默认人机对局，你执黑先手；点「人机对局」可切换成双人同屏。",
        "点「重开」随时重新开局。",
    ],
    "贪吃蛇": [
        "滑动屏幕、按方向键，或点下方的方向按钮来控制蛇头转向。",
        "吃到果冻身体变长、得分加 1，速度也会越来越快。",
        "撞到边界或自己的身体就结束。",
        "点「开始」出发，最高分会自动保存。",
    ],
    "找不同": [
        "上下两幅风景画里藏着若干处不同，点任意一幅画上的不同处都算找到。",
        "找对会画圈标出；点空了只会泛起一圈水波，不扣分。",
        "全部找完过关，点「下一关」继续下一幅。",
        "顶部「简单 / 普通 / 困难」分别有 3 / 4 / 5 处不同，难度越高差别越隐蔽。",
    ],
    "泡泡龙": [
        "按住屏幕拖动瞄准，松手发射，泡泡会沿直线飞上去。",
        "3 个及以上同色泡泡相连就会爆掉，失去支撑的泡泡会一起掉落。",
        "泡泡压到最下面的警戒线就失败，全部清空就过关。",
        "右下角预告「下一颗」的颜色，先规划再出手。",
    ],
    "倒水": [
        "先点一瓶拿起来，再点另一瓶倒过去，顶部同色的会一次全倒进去。",
        "只能倒进空瓶，或倒进顶部同色且没满的瓶子，每瓶最多装 4 层。",
        "把每瓶都倒成纯色（满瓶或空瓶）就过关。",
        "「撤销」退回上一步，「提示」用薄荷色和橙色标出建议的一倒，「重来」重开本关。",
    ],
}

MASK = """<!-- 玩法说明 -->
<div class="gmask" id="ghelpMask">
  <div class="gcard" role="dialog" aria-modal="true" aria-labelledby="ghelpTitle">
    <h2 id="ghelpTitle">玩法说明</h2>
    <ul class="grules">
{rules}
    </ul>
    <button class="gok" id="ghelpOk" type="button">知道了</button>
  </div>
</div>
<script>
(function(){{
  var m=document.getElementById("ghelpMask");
  document.getElementById("ghelpBtn").addEventListener("click",function(){{m.classList.add("on")}});
  document.getElementById("ghelpOk").addEventListener("click",function(){{m.classList.remove("on")}});
  m.addEventListener("click",function(e){{if(e.target===m)m.classList.remove("on")}});
}})();
</script>
<!-- /玩法说明 -->
"""

for title, rules in RULES.items():
    path = os.path.join(SRC, title + '.html')
    s = open(path, encoding='utf-8').read()

    # 幂等：先摘掉旧注入
    s = re.sub(r'\n  /\* ---------- 玩法说明 ---------- \*/.*?\n(?=</style>)', '\n', s, flags=re.S)
    s = s.replace('\n  <button class="ghelp" id="ghelpBtn" type="button" aria-label="玩法说明">玩法</button>', '')
    s = re.sub(r'<!-- 玩法说明 -->.*?<!-- /玩法说明 -->\n', '', s, flags=re.S)

    # 1) 样式
    assert s.count('</style>') == 1
    s = s.replace('</style>', CSS + '</style>', 1)

    # 2) 标题栏按钮
    pat = re.compile(r'(<h1>' + re.escape(title) + r'</h1>)')
    assert len(pat.findall(s)) == 1, title
    s = pat.sub(
        lambda m: m.group(1) + '\n  <button class="ghelp" id="ghelpBtn" type="button" aria-label="玩法说明">玩法</button>',
        s, count=1)

    # 3) 说明卡 + 脚本
    items = '\n'.join('      <li>' + r + '</li>' for r in rules)
    assert s.count('</body>') == 1
    s = s.replace('</body>', MASK.format(rules=items) + '</body>', 1)

    open(path, 'w', encoding='utf-8').write(s)
    print('ok', title, len(s))
