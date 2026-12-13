"""timeline.json → units/<课时>/prod/comp/（HyperFrames 工程）。

用法：python tools/build_comp.py <课时>
结构：
  index.html              根合成：背景、HUD、全部配音（绝对时间）、各模块子合成宿主（预览 / 整片渲染用）
  segs/seg-<模块>.html     分段渲染页（无音频，只依赖本段，前面的段变长不影响本段缓存）
  compositions/mod-*.html 每个模块一个子合成：按 cue 的 layout.type 调 R_<type> 生成版式（时间为模块内局部时间）
  segments.json           分段与音频清单，给 render_segments.py
配色字体读 data/brand.json；字幕不烧进画面（播放器渲染）；缺配图显示占位面板，缺讲师视频显示占位卡。
"""
from __future__ import annotations

import html
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
import teacher_pip  # noqa: E402

W, H = 1920, 1080
FPS = 30
HF_VERSION = "0.8.111"
AV_LEAD = 0.08            # 视频解码比实测晚约 2 帧出现，提前 0.08 秒开始，口型与配音对齐
HERO = {"image", "avatar", "listen", "chat", "quiz_intro", "quiz_hold", "title"}
# 工程里的字体文件 ← (源字体, 字体族, 字重, 是否按课程用字裁子集)
FONT_FILES = {"brand-sans-400.woff2": ("NotoSansSC-Regular.otf", "Brand Sans", 400, True),
              "brand-sans-700.woff2": ("NotoSansSC-Bold.otf", "Brand Sans", 700, True),
              "brand-kai-400.woff2": ("LXGWWenKai-Regular.ttf", "Brand Kai", 400, True),
              "brand-en.woff2": ("InterVariable-latin.woff2", "Brand En", "100 900", False)}
UI_TEXT = ("检查点视频已暂停请在播放器里作答共题对话回顾通话纪要行动清单下一课外贸业务讲师只听风险转移配图情景图讲师视频待生成·✓"
           + "".join(chr(i) for i in range(32, 127)))
# 方案 B（商务简报 / 纸面风格）缺省色：brand.json 缺字段时补齐
B_DEFAULT = {"line": "#DDD6C8", "navy": "#15263D", "accent_soft": "#FCEBD3", "teal_soft": "#DDF1EE"}
PIP = (1600, 746, 240)    # 全程讲师小窗：右下角圆形头像（left, top, 直径），页脚上方、右缘与页脚进度条对齐
DIVIDER = 1.6             # 章节分隔页停留秒数（第 2 个环节起，叠在环节开头）


def npx_env() -> dict:
    """npx 走国内 npmmirror 直连（全局代理会拖慢国内源）。"""
    e = dict(os.environ)
    e.update(npm_config_registry="https://registry.npmmirror.com", NO_PROXY="*", no_proxy="*")
    return e


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def eid(c: dict) -> str:
    return "k" + c["id"].replace("-", "_")


def J(src: str, **kw) -> str:
    return Template(src).substitute(**{k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in kw.items()})


def brand(root: Path) -> dict:
    for p in (root / "data" / "brand.json", lib.DATA / "brand.json", lib.ROOT / "templates" / "brand.example.json"):
        if p.exists():
            return lib.read_json(p)
    return {}


def fonts_css() -> str:
    out = []
    for f, (_, fam, wt, _) in FONT_FILES.items():
        out.append(f'@font-face {{ font-family:"{fam}"; font-weight:{wt}; src:url("assets/fonts/{f}") format("woff2"); }}')
    return "\n".join(out)


def base_css(b: dict) -> str:
    """方案 B：暖白纸面 + 藏青字 + 琥珀 / 墨绿点缀；卡片白底细边框；不用发光和深色渐变。"""
    return Template("""
.clip { position:absolute; }
.cue { position:absolute; left:0; top:0; width:${W}px; height:${H}px; }
.zh { font-family:"Brand Sans"; font-weight:700; color:${ink}; }
.kai { font-family:"Brand Kai","Brand Sans"; font-weight:400; }
.en { font-family:"Brand En","Brand Sans"; font-weight:400; color:${muted}; }
.kicker { font:700 22px "Brand En","Brand Sans"; letter-spacing:.16em; color:${accent2}; text-transform:uppercase; }
.card { position:absolute; border-radius:18px; background:${panel}; border:2px solid ${line}; box-shadow:0 20px 50px rgba(20,33,61,.08); }
.chip { display:inline-block; font:600 30px "Brand Sans"; color:#8A5206; padding:12px 26px; border-radius:999px;
  background:${accent_soft}; white-space:nowrap; }
.chip i { font-style:normal; font:400 22px "Brand En","Brand Sans"; color:${muted}; margin-left:14px; }
.panel { position:absolute; overflow:hidden; border-radius:18px; background:#ECE7DC; border:2px solid ${line};
  box-shadow:0 20px 50px rgba(20,33,61,.10); }
.panel .kb { position:absolute; left:-4%; top:-4%; width:108%; height:108%; }
.panel img { position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; }
.ph { position:absolute; inset:0; display:flex; flex-direction:column; justify-content:center; align-items:center; gap:14px; padding:40px;
  background:repeating-linear-gradient(135deg, #E9E3D6 0 18px, #EFEAE0 18px 36px); text-align:center; }
.ph b { font:700 30px "Brand Sans"; color:#6F5A3C; } .ph span { font:400 24px "Brand Sans"; color:${muted}; max-width:640px; }
.term { display:grid; grid-template-columns:320px 1fr; overflow:hidden; }
.term .ab { background:${navy}; color:#fff; display:flex; flex-direction:column; justify-content:center; align-items:center; padding:56px 10px; }
.term .ab b { font:800 104px/1.15 "Brand En"; letter-spacing:.02em; }
.term .ab span { font:600 20px "Brand En"; letter-spacing:.18em; color:#C9D3E3; margin-top:18px; }
.term .df { padding:50px 54px; }
.term .name { font:700 52px/1.3 "Brand Sans"; color:${ink}; } .term .full { font:500 30px "Brand En"; color:${muted}; margin-top:10px; }
.term .risk { margin-top:36px; display:flex; align-items:center; gap:18px; font:700 28px "Brand Sans"; color:${accent2}; }
.term .risk span { display:block; height:8px; border-radius:4px; background:${accent2}; transform-origin:0 50%; }
.inquiry { overflow:hidden; }
.inquiry .bar { height:52px; background:#EFEBE3; display:flex; gap:12px; align-items:center; padding:0 22px; }
.inquiry .bar i { width:16px; height:16px; border-radius:50%; background:#D3CBBB; display:block; }
.inquiry .hd { padding:24px 40px 18px; border-bottom:2px solid ${line}; font:400 24px "Brand En","Brand Sans"; color:${muted}; }
.inquiry .hd b { color:${ink}; font-weight:600; }
.inquiry .bd { padding:28px 40px 36px; font:400 36px/1.65 "Brand En","Brand Sans"; color:${ink}; }
.inquiry mark { background:transparent; color:${ink}; padding:0 4px; }
.flow .st { display:flex; flex-direction:column; align-items:center; gap:14px; width:300px; }
.flow .dot { width:96px; height:96px; border-radius:50%; display:grid; place-items:center; font:800 40px "Brand En";
  color:${muted}; background:#E6E0D3; }
.flow .lb { font:700 36px "Brand Sans"; color:${ink}; } .flow .lb2 { font:400 24px "Brand En"; color:${muted}; }
.flow .ar { width:120px; height:6px; border-radius:3px; background:${line}; margin-top:45px; }
.compare .col { position:absolute; top:0; width:740px; height:520px; padding:50px; }
.compare .t { font:800 92px "Brand En","Brand Sans"; } .compare .d { font:700 42px "Brand Sans"; color:${ink}; margin-top:24px; }
.compare .vs { position:absolute; left:770px; top:210px; width:100px; text-align:center; font:800 40px "Brand En"; color:${muted}; }
.callout { border-left:12px solid ${accent}; padding-left:48px; }
.callout .zh { font-size:80px; line-height:1.3; } .callout .en { font-size:36px; margin-top:22px; }
.ex .row { display:flex; flex-direction:column; gap:6px; padding:22px 34px; border-radius:14px; background:${panel};
  border:2px solid ${line}; border-left:10px solid ${accent}; margin-bottom:22px; }
.ex .a { font:600 38px "Brand En","Brand Sans"; color:${ink}; } .ex .b { font:400 26px "Brand Sans"; color:${muted}; }
.mins .ln { display:grid; grid-template-columns:190px 1fr; gap:20px; padding:20px 0; border-bottom:2px solid ${line}; }
.mins .who { font:700 22px "Brand En","Brand Sans"; letter-spacing:.1em; color:${accent2}; padding-top:6px; }
.mins .ln.b .who { color:${accent}; }
.mins .l1 { font:600 32px/1.4 "Brand En"; color:${ink}; } .mins .l2 { font:400 24px/1.4 "Brand Sans"; color:${muted}; margin-top:4px; }
.spk { display:flex; flex-direction:column; align-items:center; gap:14px; margin:0 40px; position:relative; }
.spk .face { width:180px; height:180px; border-radius:50%; overflow:hidden; background:${navy}; border:6px solid #fff;
  box-shadow:0 14px 40px rgba(20,33,61,.25); display:grid; place-items:center; font:700 54px "Brand Sans"; color:#fff; }
.spk .face img { width:100%; height:100%; object-fit:cover; }
.spk .ring { position:absolute; left:-10px; top:-10px; width:200px; height:200px; border-radius:50%; border:6px solid ${accent}; opacity:0; }
.spk .nm { font:700 24px "Brand En","Brand Sans"; color:#fff; background:${navy}; padding:6px 18px; border-radius:999px; }
.avwin { position:absolute; overflow:hidden; border-radius:20px; background:${navy}; box-shadow:0 30px 70px rgba(20,33,61,.25); }
.np { background:rgba(255,255,255,.96); border-radius:10px; padding:8px 18px; font:700 24px "Brand Sans"; color:${ink};
  box-shadow:0 6px 20px rgba(0,0,0,.18); }
.pipbg { border-radius:50%; background:${accent_soft}; box-shadow:0 10px 30px rgba(20,33,61,.18); }
.pipv { border-radius:50%; object-fit:cover; }
.pipring { border-radius:50%; border:4px solid ${accent}; box-sizing:border-box; }
.np small { display:block; font:400 17px "Brand Sans"; color:${muted}; }
.quizhold { padding:56px 66px; }
.quizhold .k { display:flex; align-items:center; gap:16px; font:700 24px "Brand En"; letter-spacing:.14em; color:${accent2}; }
.quizhold .k i { width:44px; height:44px; border-radius:10px; border:3px solid ${accent2}; display:grid; place-items:center;
  font-style:normal; font-size:26px; }
.quizhold .q { font:700 54px/1.3 "Brand Sans"; color:${ink}; margin-top:22px; }
.quizhold .s { font:400 28px "Brand En","Brand Sans"; color:${muted}; margin-top:14px; }
.quizhold .pb { height:8px; border-radius:4px; background:${line}; margin-top:36px; overflow:hidden; }
.quizhold .pb i { display:block; height:100%; background:${accent}; }
.ck .r { display:flex; gap:26px; align-items:flex-start; padding:24px 0; border-bottom:2px solid ${line}; }
.ck .box { width:54px; height:54px; border-radius:12px; background:${accent2}; color:#fff; display:grid; place-items:center;
  font:700 32px "Brand En"; flex:none; }
.ck b { font:700 38px/1.35 "Brand Sans"; color:${ink}; display:block; } .ck span { font:400 24px "Brand En"; color:${muted}; }
.nextbar { background:${navy}; color:#fff; border-radius:16px; padding:26px 40px; display:flex; justify-content:space-between; align-items:center; }
.nextbar b { font:700 34px "Brand Sans"; } .nextbar span { font:600 22px "Brand En"; color:#C9D3E3; letter-spacing:.14em; }
.divider { left:0; top:0; width:${W}px; height:${H}px; background:${bg}; overflow:hidden; }
.divider .num { position:absolute; left:0; top:0; width:620px; height:${H}px; background:${navy}; display:flex; flex-direction:column;
  justify-content:center; padding-left:110px; }
.divider .num b { font:800 260px/1 "Brand En"; color:${accent}; }
.divider .num span { font:600 26px "Brand En"; letter-spacing:.2em; color:#C9D3E3; margin-top:14px; text-transform:uppercase; }
.divider .tx { position:absolute; left:740px; top:0; height:${H}px; display:flex; flex-direction:column; justify-content:center; }
.divider .tx .zh { font-size:96px; margin-top:22px; } .divider .tx .en { font-size:34px; margin-top:12px; }
""").substitute(W=W, H=H, **{**B_DEFAULT, **b})


class Ctx:
    def __init__(self, u: dict, mod: dict, comp: Path, cast: dict, briefs: dict):
        self.u, self.m, self.comp, self.cast, self.briefs = u, mod, comp, cast, briefs
        self.t0 = mod["start"]
        self.html, self.js = [], []
        self.hold = 0.0          # 环节开头被章节分隔页盖住的秒数：这段时间里内容先不显示，分隔页淡出时再淡入

    def loc(self, t: float) -> float:
        return round(t - self.t0, 3)

    def img_src(self, key: str | None) -> str | None:
        if key and (self.comp / "assets" / "img" / f"{key}.jpg").exists():
            return f"assets/img/{key}.jpg"
        return None


# ------------------------------------------------------------------ 公共小部件
def enter(cx: Ctx, sel: str, t: float, kind="up", dur=.5):
    f = {"up": "{opacity:0,y:30}", "pop": "{opacity:0,scale:.8}", "left": "{opacity:0,x:-40}", "right": "{opacity:0,x:40}",
         "fade": "{opacity:0}"}[kind]
    to = {"up": "opacity:1,y:0", "pop": "opacity:1,scale:1", "left": "opacity:1,x:0", "right": "opacity:1,x:0",
          "fade": "opacity:1"}[kind]
    ease = "back.out(1.8)" if kind == "pop" else "power3.out"
    cx.js.append(f'tl.fromTo("{sel}",{f},{{{to},duration:{dur},ease:"{ease}"}},{t:.3f});')


def cue_box(cx: Ctx, c: dict, inner: str, fade_in: bool = True) -> str:
    st, d = cx.loc(c["start"]), c["end"] - c["start"]
    cid = eid(c)
    if cx.hold and st < cx.hold:           # 分隔页还盖着：等它开始淡出时再淡入，交叉过渡
        cx.js.append(J('tl.fromTo("#c$i",{opacity:0},{opacity:1,duration:.35,ease:"power1.out"},$t);', i=cid,
                       t=max(st, cx.hold - 0.35)))
    elif fade_in:
        cx.js.append(J('tl.fromTo("#c$i",{opacity:0},{opacity:1,duration:.3,ease:"power1.out"},$t);', i=cid, t=st))
    else:
        cx.js.append(J('tl.set("#c$i",{opacity:1},$t);', i=cid, t=st))
    cx.js.append(J('tl.to("#c$i",{opacity:0,duration:.25,ease:"power1.in"},$t);', i=cid, t=st + d - 0.25))
    return (f'<div id="c{cid}" class="clip cue" data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="8" '
            f'data-layout-allow-overlap>{inner}</div>')


def panel(cx: Ctx, pid: str, key: str, st: float, d: float, rect=(1000, 190, 820, 560)) -> None:
    x, y, w, h = rect
    src = cx.img_src(key)
    inner = (f'<div class="kb" id="{pid}-kb"><img src="{src}" alt="" /></div>' if src else
             f'<div class="ph"><b>配图 {esc(key)} · 待生成</b><span>{esc(cx.briefs.get(key, ""))}</span></div>')
    cx.html.append(f'<div id="{pid}" class="clip panel" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px" '
                   f'data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="6">{inner}</div>')
    cx.js.append(J('tl.fromTo("#$p",{opacity:0,y:30},{opacity:1,y:0,duration:.6,ease:"power3.out"},$t);', p=pid, t=st))
    if src:
        cx.js.append(J('tl.fromTo("#$p-kb",{scale:1},{scale:1.06,duration:$d,ease:"none"},$t);', p=pid, d=d, t=st))
    cx.js.append(J('tl.to("#$p",{opacity:0,duration:.3},$t);', p=pid, t=st + d - 0.3))


def face(cx: Ctx, who: str) -> str:
    key = cx.cast.get(who, {}).get("avatar_img")
    src = cx.img_src(key)
    name = cx.cast.get(who, {}).get("zh", who)
    return f'<img src="{src}" alt="" />' if src else esc(name[:1])


def pane(c: dict) -> tuple[int, int]:
    """有配图面板时内容在左半屏，否则居中整宽。返回 (left, width)。"""
    return (100, 860) if c.get("_panel") else (160, 1600)


def starts(cx: Ctx, c: dict) -> list[float]:
    return [cx.loc(a) for a, _ in c["spans"]] or [cx.loc(c["start"])]


# ------------------------------------------------------------------ 版式
def R_title(cx: Ctx, c: dict):
    L, cid, st = c["layout"], eid(c), cx.loc(c["start"])
    if c.get("img"):
        panel(cx, f"pn-{cid}", c["img"][0], st, c["end"] - c["start"])
    title = L.get("zh") or cx.m["title"]
    inner = (f'<div id="{cid}-b" style="position:absolute;left:160px;top:380px;width:{760 if c.get("img") else 1600}px">'
             f'<div class="kicker">{esc(L.get("kicker", ""))}</div>'
             f'<div class="zh" style="font-size:96px;margin-top:20px">{esc(title)}</div>'
             f'<div class="en" style="font-size:36px;margin-top:14px">{esc(L.get("en", cx.m["title_en"]))}</div></div>')
    enter(cx, f"#{cid}-b", st + 0.15, "left", .6)
    cx.html.append(cue_box(cx, c, inner))


def R_callout(cx: Ctx, c: dict):
    L, cid, st = c["layout"], eid(c), cx.loc(c["start"])
    x, w = pane(c)
    inner = (f'<div class="callout" id="{cid}-b" style="position:absolute;left:{x}px;top:330px;width:{w}px">'
             f'<div class="zh">{esc(L.get("zh", ""))}</div><div class="en">{esc(L.get("en", ""))}</div></div>')
    enter(cx, f"#{cid}-b", st + 0.1, "up", .6)
    cx.html.append(cue_box(cx, c, inner))


def R_chips(cx: Ctx, c: dict):
    L, cid = c["layout"], eid(c)
    x, w = pane(c)
    items = L.get("items", [])
    chips = "".join(f'<div class="chip" id="{cid}-i{k}" style="margin:0 18px 22px 0">{esc(a)}<i>{esc(b)}</i></div>'
                    for k, (a, b) in enumerate(items))
    inner = (f'<div style="position:absolute;left:{x}px;top:250px;width:{w}px">'
             f'<div class="kicker" style="margin-bottom:30px">{esc(L.get("kicker", ""))}</div>{chips}</div>')
    ts = starts(cx, c)
    for k in range(len(items)):
        enter(cx, f"#{cid}-i{k}", (ts[k] if k < len(ts) else ts[-1] + 0.4 * k) + 0.1, "pop", .45)
    cx.html.append(cue_box(cx, c, inner))


def R_examples(cx: Ctx, c: dict):
    L, cid = c["layout"], eid(c)
    x, w = pane(c)
    rows = L.get("rows", [])
    body = "".join(f'<div class="row" id="{cid}-r{k}"><div class="a">{esc(a)}</div><div class="b">{esc(b)}</div></div>'
                   for k, (a, b) in enumerate(rows))
    inner = f'<div class="ex" style="position:absolute;left:{x}px;top:230px;width:{w}px">{body}</div>'
    ts = starts(cx, c)
    for k in range(len(rows)):
        enter(cx, f"#{cid}-r{k}", (ts[k] if k < len(ts) else ts[-1]) + 0.1, "left")
    cx.html.append(cue_box(cx, c, inner))


def R_compare(cx: Ctx, c: dict):
    L, cid, st = c["layout"], eid(c), cx.loc(c["start"])
    b = cx.u["_brand"]
    (lt, ld), (rt, rd) = L["left"], L["right"]
    inner = (f'<div class="compare" style="position:absolute;left:100px;top:250px;width:1640px;height:520px">'
             f'<div class="col card" id="{cid}-l" style="left:0"><div class="t" style="color:{b["accent2"]}">{esc(lt)}</div>'
             f'<div class="d">{esc(ld)}</div></div><div class="vs">VS</div>'
             f'<div class="col card" id="{cid}-r" style="left:900px"><div class="t" style="color:{b["accent"]}">{esc(rt)}</div>'
             f'<div class="d">{esc(rd)}</div></div></div>')
    ts = starts(cx, c)
    enter(cx, f"#{cid}-l", st + 0.1, "left")
    enter(cx, f"#{cid}-r", (ts[1] if len(ts) > 1 else st + 0.5) + 0.1, "right")
    cx.html.append(cue_box(cx, c, inner))


R_versus = R_compare


def R_term(cx: Ctx, c: dict):
    """术语索引卡：左侧藏青色块放缩写，右侧中文名 + 英文全称；有 risk 时画一条“风险转移点”进度条。"""
    L, cid, st = c["layout"], eid(c), cx.loc(c["start"])
    x, w = pane(c)
    w = min(w, 1300)
    risk = (f'<div class="risk" id="{cid}-rk"><span id="{cid}-rb" style="width:220px"></span>风险转移：{esc(L["risk"])}</div>'
            if L.get("risk") else "")
    inner = (f'<div class="term card" id="{cid}-c" style="left:{x}px;top:220px;width:{w}px">'
             f'<div class="ab" id="{cid}-a"><b>{esc(L["abbr"])}</b><span>TERM</span></div>'
             f'<div class="df"><div class="name" id="{cid}-n">{esc(L.get("zh", ""))}</div>'
             f'<div class="full" id="{cid}-f">{esc(L.get("en", ""))}</div>{risk}</div></div>')
    enter(cx, f"#{cid}-c", st + 0.1, "up", .5)
    enter(cx, f"#{cid}-n", st + 0.45, "left")
    enter(cx, f"#{cid}-f", st + 0.7, "left")
    if risk:
        ts = starts(cx, c)
        t = (ts[1] if len(ts) > 1 else st + 1.4)
        enter(cx, f"#{cid}-rk", t, "fade", .3)
        cx.js.append(J('tl.fromTo("#$i-rb",{scaleX:0},{scaleX:1,duration:.8,ease:"power2.out"},$t);', i=cid, t=t))
    cx.html.append(cue_box(cx, c, inner))


def R_inquiry(cx: Ctx, c: dict):
    """询盘 / 邮件卡片：逐行出现，mark 里的短语按句子节奏依次高亮。"""
    L, cid, st = c["layout"], eid(c), cx.loc(c["start"])
    body = []
    marks = L.get("mark", [])
    occ = {m: [] for m in range(len(marks))}          # 每个高亮短语的全部出现位置（元素 id 各不相同）
    for k, line in enumerate(L.get("body", [])):
        t = esc(line)
        for m, ph in enumerate(marks):
            if esc(ph) in t:
                mid = f"{cid}-m{m}x{len(occ[m])}"
                occ[m].append("#" + mid)
                t = t.replace(esc(ph), f'<mark id="{mid}">{esc(ph)}</mark>', 1)
        body.append(f'<div id="{cid}-l{k}">{t}</div>')
    inner = (f'<div class="inquiry card" id="{cid}-c" style="left:200px;top:150px;width:1520px">'
             f'<div class="bar"><i></i><i></i><i></i></div>'
             f'<div class="hd">From: <b>{esc(L.get("sender", ""))}</b>　　Subject: <b>{esc(L.get("subject", ""))}</b></div>'
             f'<div class="bd">{"".join(body)}</div></div>')
    enter(cx, f"#{cid}-c", st + 0.1, "up", .6)
    for k in range(len(body)):
        enter(cx, f"#{cid}-l{k}", st + 0.5 + 0.35 * k, "fade", .4)
    ts = starts(cx, c)
    for m in range(len(marks)):
        t = (ts[m + 1] if m + 1 < len(ts) else ts[-1] + 0.8 * m) + 0.2
        if not occ[m]:
            continue
        cx.js.append(f'tl.fromTo("{",".join(occ[m])}",{{boxShadow:"inset 0 0px 0 #FBD38D"}},'
                     f'{{boxShadow:"inset 0 -20px 0 #FBD38D",duration:.4}},{t:.3f});')
    cx.html.append(cue_box(cx, c, inner))


def R_flow(cx: Ctx, c: dict):
    """流程条：3–5 步，按句子节奏逐步点亮。"""
    L, cid = c["layout"], eid(c)
    b = cx.u["_brand"]
    steps = L["steps"]
    parts = []
    for k, (zh, en) in enumerate(steps):
        if k:
            parts.append(f'<div class="ar" id="{cid}-a{k}"></div>')
        parts.append(f'<div class="st" id="{cid}-s{k}"><div class="dot" id="{cid}-d{k}">{k + 1}</div>'
                     f'<div class="lb">{esc(zh)}</div><div class="lb2">{esc(en)}</div></div>')
    inner = (f'<div class="flow" style="position:absolute;left:0;top:340px;width:{W}px;display:flex;justify-content:center">'
             f'{"".join(parts)}</div>')
    ts = starts(cx, c)
    st, d = cx.loc(c["start"]), c["speech"]
    for k in range(len(steps)):
        t = ts[k] if len(ts) == len(steps) else st + d * k / len(steps)
        enter(cx, f"#{cid}-s{k}", t, "up", .4)
        cx.js.append(f'tl.to("#{cid}-d{k}",{{backgroundColor:"{b["accent"]}",color:"#ffffff",duration:.3}},{t + 0.2:.3f});')
        if k:
            cx.js.append(f'tl.to("#{cid}-a{k}",{{backgroundColor:"{b["accent2"]}",duration:.3}},{t:.3f});')
    cx.html.append(cue_box(cx, c, inner))


def R_image(cx: Ctx, c: dict):
    L, cid, st = c["layout"], eid(c), cx.loc(c["start"])
    if c.get("img"):
        panel(cx, f"pn-{cid}", c["img"][0], st, c["end"] - c["start"], rect=(160, 170, 1600, 690))
    cap = (f'<div class="chip" id="{cid}-cap" style="position:absolute;left:200px;top:760px">{esc(L.get("zh", ""))}'
           f'<i>{esc(L.get("en", ""))}</i></div>') if L.get("zh") else ""
    if cap:
        enter(cx, f"#{cid}-cap", st + 0.5, "up")
    cx.html.append(cue_box(cx, c, cap))


def checkpoint_card(cx: Ctx, qz: dict, cid: str) -> str:
    """检查点卡：第几个 / 共几个 + 第一道题的中文题干 + “视频已暂停”提示 + 进度。"""
    k, n, qids = qz["k"], qz["n"], qz["questions"]
    qs = cx.u.get("_qs", {})
    stem = (qs.get(qids[0], {}).get("stem") or {}).get("zh") or "请回答下面的问题"
    more = f"共 {len(qids)} 题 · " if len(qids) > 1 else ""
    return (f'<div class="quizhold card" id="{cid}-q" style="left:460px;top:250px;width:1000px">'
            f'<div class="k"><i>✓</i>CHECKPOINT {k} / {n}</div><div class="q">{esc(stem)}</div>'
            f'<div class="s">{more}视频已暂停，请在播放器里作答 · Answer in the player</div>'
            f'<div class="pb"><i style="width:{100 * k / n:.0f}%"></i></div></div>')


def R_quiz_intro(cx: Ctx, c: dict):
    """检查点卡入场；紧接着的定格段显示同一张卡（不淡入，避免闪一下）。"""
    cid, st = eid(c), cx.loc(c["start"])
    nxt = next((x for x in cx.u["cues"] if x["kind"] == "QZ" and x["start"] >= c["end"] - 0.01), None)
    if not nxt:
        return R_fallback(cx, c)
    inner = checkpoint_card(cx, cx.u["_qz"][nxt["id"]], cid)
    enter(cx, f"#{cid}-q", st + 0.1, "up", .5)
    cx.html.append(cue_box(cx, c, inner))


def R_quiz_hold(cx: Ctx, c: dict):
    """答题定格：播放器在此暂停并用抽屉出题，画面保持静止。"""
    cx.html.append(cue_box(cx, c, checkpoint_card(cx, cx.u["_qz"][c["id"]], eid(c)), fade_in=False))


def R_avatar(cx: Ctx, c: dict):
    """业务场景（开场）/ 行动清单（小结）：右侧讲师“视频会议窗口”+ 姓名牌，左侧课题或行动清单 + 下一课预告。"""
    cid, st, d = eid(c), cx.loc(c["start"]), c["end"] - c["start"]
    stem = c["audio"][0]
    u = cx.u
    wx, wy, ww, wh = 1310, 96, 486, 864
    if u.get("_pip"):                      # 全程讲师小窗：讲师在右下角圆形头像里，这里只放姓名牌
        t = cx.cast.get("teacher", {})
        px, py, pd = PIP
        cx.html.append(f'<div id="{cid}-np" class="clip np" style="right:{W - px + 16}px;top:{py + pd - 96}px" data-start="{st:.3f}" '
                       f'data-duration="{d:.3f}" data-track-index="{u["_trk"]()}" data-layout-allow-overlap>'
                       f'{esc(t.get("name", t.get("zh", "讲师")))}<small>{esc(t.get("role", ""))}</small></div>')
        cx.js.append(J('tl.fromTo("#$i-np",{opacity:0,x:20},{opacity:1,x:0,duration:.5},$t);', i=cid, t=max(st + 0.6, cx.hold)))
        cx.js.append(J('tl.to("#$i-np",{opacity:0,duration:.25},$t);', i=cid, t=st + d - 0.25))
    elif (cx.comp / "assets" / "clips" / f"{stem}.webm").exists():
        cx.html.append(f'<div id="{cid}-w" class="clip avwin" style="left:{wx}px;top:{wy}px;width:{ww}px;height:{wh}px" '
                       f'data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="5"></div>')
        cx.html.append(f'<video id="{cid}-av" class="clip" src="assets/clips/{stem}.webm" muted playsinline '
                       f'data-start="{max(0.0, st - AV_LEAD):.3f}" data-duration="{c["speech"]:.3f}" '
                       f'data-track-index="{u["_trk"]()}" data-hf-media-start-basis="local" '
                       f'style="left:{wx}px;top:{wy}px;width:{ww}px;height:{wh}px;border-radius:20px;object-fit:cover"></video>')
        t = cx.cast.get("teacher", {})
        cx.html.append(f'<div id="{cid}-np" class="clip np" style="left:{wx + 18}px;top:{wy + wh - 92}px" data-start="{st:.3f}" '
                       f'data-duration="{d:.3f}" data-track-index="{u["_trk"]()}">{esc(t.get("name", t.get("zh", "讲师")))}'
                       f'<small>{esc(t.get("role", ""))}</small></div>')
        cx.js.append(J('tl.fromTo("#$i-np",{opacity:0,x:-20},{opacity:1,x:0,duration:.5},$t);', i=cid, t=max(st + 0.6, cx.hold)))
        cx.js.append(J('tl.to("#$i-np",{opacity:0,duration:.25},$t);', i=cid, t=st + d - 0.25))
    else:
        cx.html.append(f'<div id="{cid}-w" class="clip avwin" style="left:{wx}px;top:{wy}px;width:{ww}px;height:{wh}px" '
                       f'data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="5"><div class="ph">'
                       f'<b>讲师视频待生成</b><span>{esc(stem)}</span></div></div>')
    if not u.get("_pip"):
        cx.js.append(J('tl.fromTo("#$i-w",{opacity:0,y:40},{opacity:1,y:0,duration:.6,ease:"power3.out"},$t);', i=cid, t=st))
    mods = [m["code"] for m in u["modules"]]
    kick = f'{mods.index(c["mod"]) + 1:02d} · {esc(cx.m["title"])} {esc(cx.m["title_en"])}'
    if c["mod"] == mods[0]:
        inner = (f'<div style="position:absolute;left:150px;top:250px;width:1060px">'
                 f'<div id="{cid}-k" class="kicker">{kick} · L{u["lesson"]:02d}</div>'
                 f'<div id="{cid}-z" class="zh" style="font-size:88px;margin-top:24px;line-height:1.2">{esc(u["title"])}</div>'
                 f'<div id="{cid}-e" class="en" style="font-size:36px;margin-top:18px">{esc(u["title_en"])}</div></div>')
        enter(cx, f"#{cid}-k", st + 0.2, "left")
        enter(cx, f"#{cid}-z", st + 0.4, "up", .7)
        enter(cx, f"#{cid}-e", st + 0.7, "up")
    else:
        rows = "".join(f'<div class="r" id="{cid}-r{k}"><div class="box">✓</div><div><b>{esc(a)}</b><span>{esc(b)}</span></div></div>'
                       for k, (a, b) in enumerate(u["recap"]))
        nx = u.get("_next")
        bar = (f'<div class="nextbar" id="{cid}-nx" style="position:absolute;left:150px;top:800px;width:1060px">'
               f'<b>下一课：{esc(nx["title"])}</b><span>NEXT · L{nx["lesson"]:02d}</span></div>') if nx else ""
        inner = (f'<div class="ck" style="position:absolute;left:150px;top:170px;width:1060px">'
                 f'<div id="{cid}-k" class="kicker" style="margin-bottom:14px">{kick}</div>{rows}</div>{bar}')
        enter(cx, f"#{cid}-k", st + 0.2, "left")
        for k in range(len(u["recap"])):
            enter(cx, f"#{cid}-r{k}", st + 0.6 + 0.45 * k, "left")
        if nx:
            enter(cx, f"#{cid}-nx", st + 0.8 + 0.45 * len(u["recap"]), "up")
    cx.html.append(cue_box(cx, c, inner))


def R_fallback(cx: Ctx, c: dict):
    x, w = pane(c)
    lines = "".join(f'<div class="zh" style="font-size:52px;margin-bottom:18px">{esc(s)}</div>' for s in c.get("zh", []))
    cx.html.append(cue_box(cx, c, f'<div style="position:absolute;left:{x}px;top:300px;width:{w}px">{lines}</div>'))


def scene_bg(cx: Ctx, rid: str, key: str, st: float, d: float):
    src = cx.img_src(key)
    bgc = cx.u["_brand"]["bg"]
    inner = (f'<div class="kb" id="{rid}-kb" style="position:absolute;left:-3%;top:-3%;width:106%;height:106%">'
             f'<img src="{src}" alt="" style="position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;'
             f'filter:blur(6px) brightness(.45)" /></div>' if src else
             f'<div class="ph" style="justify-content:flex-end;padding-bottom:150px"><b>情景图 {esc(key)} · 待生成</b></div>')
    cx.html.append(f'<div id="{rid}" class="clip" style="left:0;top:0;width:{W}px;height:{H}px;overflow:hidden;background:{bgc}" '
                   f'data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="4" data-layout-allow-overlap '
                   f'data-layout-allow-occlusion>{inner}</div>')
    cx.js.append(J('tl.fromTo("#$r",{opacity:0},{opacity:1,duration:.6},$t);tl.to("#$r",{opacity:0,duration:.4},$t2);',
                   r=rid, t=st, t2=st + d - 0.4))


def R_listen_run(cx: Ctx, run: list[dict]):
    """对话第一遍：只听。情景图压暗 + 说话人头像轮流发光 + 句数计数；不出台词，答题前不泄题。"""
    a, b = run[0], run[-1]
    st, d = cx.loc(a["start"]), b["end"] - a["start"]
    rid = "lsn" + eid(a)
    scene_bg(cx, rid + "bg", cx.u["dialogue"]["img"], st, d)
    speakers = list(dict.fromkeys(c["who"] for c in run))
    av = "".join(f'<div class="spk"><div class="face">{face(cx, s)}</div><div class="ring" id="{rid}-r-{s}"></div>'
                 f'<div class="nm">{esc(cx.cast.get(s, {}).get("en", s))}</div></div>' for s in speakers)
    inner = (f'<div class="chip" style="position:absolute;left:160px;top:200px;border-color:{cx.u["_brand"]["accent"]}">'
             f'只听 · Listen only</div><div class="chip" id="{rid}-cnt" style="position:absolute;right:160px;top:200px"></div>'
             f'<div style="position:absolute;left:0;top:400px;width:{W}px;display:flex;justify-content:center">{av}</div>')
    cx.html.append(f'<div id="{rid}" class="clip cue" data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="8" '
                   f'data-layout-allow-overlap>{inner}</div>')
    cx.js.append(J('tl.fromTo("#$r",{opacity:0},{opacity:1,duration:.4},$t);tl.to("#$r",{opacity:0,duration:.3},$t2);',
                   r=rid, t=st, t2=st + d - 0.3))
    cx.js.append(f'const cnt_{rid}=document.getElementById("{rid}-cnt");tl.call(()=>{{cnt_{rid}.textContent="";}},null,0);')
    for k, c in enumerate(run):
        t0, t1 = cx.loc(c["start"]), cx.loc(c["start"] + c["speech"])
        cx.js.append(f'tl.call(()=>{{cnt_{rid}.textContent="{k + 1} / {len(run)}";}},null,{t0:.3f});')
        cx.js.append(J('tl.fromTo("#$r-r-$s",{opacity:0,scale:.9},{opacity:1,scale:1,duration:.2,immediateRender:false},$t0);'
                       'tl.to("#$r-r-$s",{opacity:0,duration:.25},$t1);', r=rid, s=c["who"], t0=t0, t1=t1))


CHAT_VIEW, CHAT_GAP = 620, 22         # 对话回顾气泡区：可见高度（220→840 像素）、气泡间距


def _wrap(text: str, per_line: float) -> int:
    """按单词估算折行数（英文）；中文按字数。"""
    if any("一" <= ch <= "鿿" for ch in text):
        return max(1, -(-len(text) // int(per_line)))
    lines, cur = 1, 0
    for w in text.split():
        if cur and cur + 1 + len(w) > per_line:
            lines, cur = lines + 1, len(w)
        else:
            cur += (1 if cur else 0) + len(w)
    return lines


def bubble_height(en: str, zh: str) -> int:
    """纪要一行的高度（沿用旧名）：英文 32px 每行约 38 字符（实测，宁可多估一行）、行高 45；中文 24px 每行约 28 字、行高 34；上下留白 44。"""
    return 44 + _wrap(en, 38) * 45 + 4 + _wrap(zh, 28) * 34


def chat_shifts(hs: list[int], view: int = CHAT_VIEW, gap: int = CHAT_GAP) -> list[int]:
    """第 k 条出现时整列需要上移的量：保证它完整露出，只往上移、不回跳。"""
    out, top, cur = [], 0, 0
    for h in hs:
        cur = max(cur, top + h - view, 0)
        out.append(cur)
        top += h + gap
    return out


def R_chat_run(cx: Ctx, run: list[dict]):
    """对话回顾：左侧情景图，右侧“通话纪要”逐句累积（说话人列 + 英文原句 + 中文释义），当前句点亮、之前的变淡；放不下时整列上移。"""
    a, b = run[0], run[-1]
    st, d = cx.loc(a["start"]), b["end"] - a["start"]
    rid = "cht" + eid(a)
    panel(cx, rid + "pn", cx.u["dialogue"]["img"], st, d, rect=(100, 200, 760, 540))
    first_who = run[0]["who"]
    hs = [bubble_height(c["en"][0], c["zh"][0]) for c in run]
    rows = "".join(f'<div class="ln{"" if c["who"] == first_who else " b"}" id="{rid}-m{k}">'
                   f'<div class="who">{esc(cx.cast.get(c["who"], {}).get("en", c["who"])).upper()}</div>'
                   f'<div><div class="l1">{esc(c["en"][0])}</div><div class="l2">{esc(c["zh"][0])}</div></div></div>'
                   for k, c in enumerate(run))
    inner = (f'<div class="mins" style="position:absolute;left:920px;top:150px;width:900px">'
             f'<div class="kicker" id="{rid}-k">对话回顾 · 通话纪要 Call Notes</div>'
             f'<div style="position:relative;margin-top:14px;width:900px;height:{CHAT_VIEW}px;overflow:hidden">'
             f'<div id="{rid}-col" style="position:absolute;left:0;top:0;width:900px">{rows}</div></div></div>')
    cx.html.append(f'<div id="{rid}" class="clip cue" data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="8" '
                   f'data-layout-allow-overlap>{inner}</div>')
    cx.js.append(J('tl.fromTo("#$r",{opacity:0},{opacity:1,duration:.4},$t);tl.to("#$r",{opacity:0,duration:.3},$t2);',
                   r=rid, t=st, t2=st + d - 0.3))
    prev = 0
    for k, (c, sh) in enumerate(zip(run, chat_shifts(hs, gap=0))):
        t0 = cx.loc(c["start"])
        if sh != prev:
            cx.js.append(J('tl.to("#$r-col",{y:$y,duration:.45,ease:"power2.inOut"},$t);', r=rid, y=str(-sh), t=t0))
            prev = sh
        enter(cx, f"#{rid}-m{k}", t0 + 0.05, "up", .4)
        if k:
            cx.js.append(J('tl.to("#$r-m$p",{opacity:.38,duration:.3},$t);', r=rid, p=str(k - 1), t=t0))


RENDER = {k[2:]: v for k, v in dict(globals()).items() if k.startswith("R_") and k not in ("R_fallback", "R_listen_run", "R_chat_run")}


# ------------------------------------------------------------------ 组装
def image_runs(cx: Ctx, cues: list[dict]):
    """连续使用同一张配图的讲解 cue 共用一个右侧面板。"""
    run = None
    for c in cues + [None]:
        key = c["img"][0] if c and c.get("img") and c["layout"]["type"] not in HERO else None
        if run and key != run[0]:
            k, a, b = run
            panel(cx, f"pn-{eid(a)}", k, cx.loc(a["start"]), b["end"] - a["start"])
            run = None
        if key:
            run = [key, run[1], c] if run else [key, c, c]
            c["_panel"] = True


def module_doc(cx: Ctx, mid: str, dur: float, b: dict) -> str:
    return f"""<!doctype html>
<html lang="zh">
<head><meta charset="UTF-8" /></head>
<body>
<template>
<style>
{fonts_css()}
#root {{ position:absolute; inset:0; width:{W}px; height:{H}px; overflow:hidden; background:transparent !important; color:{b["ink"]}; }}
{base_css(b)}
</style>
<div id="root" data-composition-id="{mid}" data-width="{W}" data-height="{H}" data-duration="{dur:.3f}">
{chr(10).join(cx.html)}
</div>
<script>
(function(){{
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(cx.js)}
window.__timelines["{mid}"] = tl;
}})();
</script>
</template>
</body>
</html>
"""


def divider(cx: Ctx, idx: int) -> None:
    """章节分隔页：环节开头叠 1.6 秒（左侧藏青色块 + 大号章节号，右侧环节名），替代左上角胶囊导航。"""
    m, u = cx.m, cx.u
    d = min(DIVIDER, m["end"] - m["start"])
    inner = (f'<div class="num" id="dv-n"><b>{idx + 1:02d}</b><span>{esc(m["title_en"])}</span></div>'
             f'<div class="tx" id="dv-t"><div class="kicker">{esc(u["_course"]["title"])} · L{u["lesson"]:02d} {esc(u["title"])}</div>'
             f'<div class="zh">{esc(m["title"])}</div><div class="en">{esc(m["title_en"])}</div></div>')
    cx.html.append(f'<div id="dv" class="divider clip" data-start="0" data-duration="{d:.3f}" data-track-index="30" '
                   f'data-layout-allow-overlap data-layout-allow-occlusion>{inner}</div>')
    cx.js.append('tl.fromTo("#dv-n",{x:-620},{x:0,duration:.45,ease:"power3.out"},0);'
                 'tl.fromTo("#dv-t",{opacity:0,x:40},{opacity:1,x:0,duration:.45,ease:"power3.out"},0.15);'
                 f'tl.to("#dv",{{opacity:0,duration:.35,ease:"power1.in"}},{d - 0.35:.3f});')


def pip_layer(cx: Ctx) -> None:
    """全程讲师小窗：本环节与各讲师连续段重叠的部分放圆形头像（底 + 视频 + 描边）。
    连续段跨环节时，后一个环节的视频用 data-media-start 从对应偏移接着播；只在连续段真正开始 / 结束处淡入淡出。
    补片：只重做开场一段时，新片段标 join_next（结尾不淡出），原连续段标 visible_from（从这里才显示）+ join_prev（接上处不淡入）。"""
    m, u = cx.m, cx.u
    x, y, d = PIP
    for k, r in enumerate(u.get("_pip", [])):
        vis = r.get("visible_from", r["start"])
        a, b = max(vis, m["start"]), min(r["end"], m["end"])
        if b - a < 0.05:
            continue
        st, du = cx.loc(a), round(b - a, 3)
        pid = f"pip-{m['code']}-{k}"
        box = f"left:{x}px;top:{y}px;width:{d}px;height:{d}px"
        allow = "data-layout-allow-overlap data-layout-allow-occlusion"
        cx.html.append(f'<div id="{pid}-bg" class="clip pipbg" style="{box}" data-start="{st:.3f}" data-duration="{du:.3f}" '
                       f'data-track-index="{u["_trk"]()}" {allow}></div>')
        sel = f"#{pid}-bg,#{pid}-r"
        if (cx.comp / "assets" / "clips" / f"{r['stem']}.webm").exists():
            vs = max(0.0, st - AV_LEAD)            # 与开场讲师窗口同样提前 AV_LEAD，补视频解码迟到的 2 帧
            ms = round(vs + m["start"] - r["start"] + AV_LEAD, 3)
            cx.html.append(f'<video id="{pid}-v" class="clip pipv" src="assets/clips/{r["stem"]}.webm" muted playsinline '
                           f'data-start="{vs:.3f}" data-duration="{b - m["start"] - vs:.3f}" data-media-start="{ms:.3f}" '
                           f'data-hf-media-start-basis="local" data-track-index="{u["_trk"]()}" {allow} style="{box}"></video>')
            sel += f",#{pid}-v"
        cx.html.append(f'<div id="{pid}-r" class="clip pipring" style="{box}" data-start="{st:.3f}" data-duration="{du:.3f}" '
                       f'data-track-index="{u["_trk"]()}" {allow}></div>')
        if vis >= m["start"] and not r.get("join_prev"):
            cx.js.append(J('tl.fromTo("$s",{opacity:0,scale:.85},{opacity:1,scale:1,duration:.45,ease:"power3.out"},$t);',
                           s=sel, t=st))
        if r["end"] <= m["end"] and not r.get("join_next"):
            cx.js.append(J('tl.to("$s",{opacity:0,scale:.85,duration:.35,ease:"power1.in"},$t);', s=sel, t=max(st, st + du - 0.35)))


def build_module(u: dict, mod: dict, comp: Path, cast: dict, briefs: dict) -> str:
    cx = Ctx(u, mod, comp, cast, briefs)
    idx = [m["code"] for m in u["modules"]].index(mod["code"])
    if idx:
        cx.hold = min(DIVIDER, mod["end"] - mod["start"])
    cues = [c for c in u["cues"] if c["mod"] == mod["code"]]
    image_runs(cx, cues)
    i = 0
    while i < len(cues):
        t = cues[i]["layout"]["type"]
        if t in ("listen", "chat"):
            j = i
            while j < len(cues) and cues[j]["layout"]["type"] == t:
                j += 1
            (R_listen_run if t == "listen" else R_chat_run)(cx, cues[i:j])
            i = j
            continue
        RENDER.get(t, R_fallback)(cx, cues[i])
        i += 1
    if idx:
        divider(cx, idx)
    pip_layer(cx)
    mid = f"mod-{mod['code']}"
    (comp / "compositions" / f"{mid}.html").write_text(module_doc(cx, mid, mod["end"] - mod["start"], u["_brand"]),
                                                       encoding="utf-8")
    return mid


def subset_font(src: Path, dst: Path, text: str) -> None:
    """按课程实际用到的字裁出 woff2 子集（中文全字体 8–25 MB，子集通常只有几十 KB）。"""
    from fontTools import subset
    opt = subset.Options()
    opt.flavor, opt.layout_features = "woff2", ["*"]
    font = subset.load_font(str(src), opt)
    s = subset.Subsetter(opt)
    s.populate(text=text)
    s.subset(font)
    subset.save_font(font, str(dst), opt)


def stage(u: dict, comp: Path, root: Path, cast: dict, course: dict | None = None) -> None:
    """字体、gsap、配图、配音、讲师视频放进工程 assets/。"""
    a = comp / "assets"
    for sub in ("fonts", "img", "audio", "clips", "vendor"):
        (a / sub).mkdir(parents=True, exist_ok=True)
    chars = set(json.dumps(u, ensure_ascii=False) + json.dumps(cast, ensure_ascii=False)
                + json.dumps(course or {}, ensure_ascii=False) + UI_TEXT)   # 页脚里的品牌名、课程名也要进子集
    for f, (src, _, _, sub) in FONT_FILES.items():
        if sub:
            subset_font(lib.ROOT / "assets" / "fonts" / src, a / "fonts" / f, "".join(sorted(chars)))
        else:
            shutil.copy2(lib.ROOT / "assets" / "fonts" / src, a / "fonts" / f)
    shutil.copy2(lib.ROOT / "assets" / "vendor" / "gsap.min.js", a / "vendor" / "gsap.min.js")
    keys = {i for c in u["cues"] for i in c.get("img", [])} | {v["avatar_img"] for v in cast.values() if v.get("avatar_img")}
    if u.get("dialogue"):
        keys.add(u["dialogue"]["img"])
    for k in keys:
        for ext in ("png", "jpg"):
            src = root / "shared" / "storyboard" / f"{k}.{ext}"
            if src.exists():
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", "scale=1920:-2", "-q:v", "3",
                                str(a / "img" / f"{k}.jpg")], check=True)
                break
    for c in u["cues"]:
        for s in c.get("audio", []):
            for src, sub in ((root / "shared" / "audio" / f"{s}.mp3", "audio"), (root / "shared" / "clips" / f"{s}.webm", "clips")):
                if src.exists():
                    shutil.copy2(src, a / sub / src.name)
    for r in teacher_pip.load(u["unit"], root):
        src = root / "shared" / "clips" / f"{r['stem']}.webm"
        if src.exists():
            shutil.copy2(src, a / "clips" / src.name)
    bgm = root / "shared" / "audio" / "bgm.mp3"
    if bgm.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(bgm), "-t", f"{u['duration']:.2f}",
                        "-af", f"afade=t=in:d=1.5,afade=t=out:st={u['duration'] - 2.5:.2f}:d=2.5", "-c:a", "libmp3lame",
                        "-q:a", "3", str(a / "audio" / "bgm_loop.mp3")], check=True)


def page(u: dict, b: dict, hosts: str, audio: str, T0: float, DS: float, extra_js: str, seg: int | None) -> str:
    """一页合成：全片（seg=None，挂全片时钟、带音频）或单段（只依赖本段，无音频）。
    方案 B：纸面底色；底部页脚（左：课程 · 课时；右：当前环节 + 4 段进度条），不放左上角导航。"""
    b = {**B_DEFAULT, **b}
    mods = u["modules"]
    labels = "".join(f'<span class="flab" id="fl-{m["code"]}">{k + 1:02d} {esc(m["title"])}</span>' for k, m in enumerate(mods))
    bars = "".join(f'<i class="fbar" id="fb-{m["code"]}"></i>' for m in mods)

    def state(j: int, t: float) -> str:
        """第 j 个环节进行中：之前的进度条藏青、当前琥珀、之后浅灰；只显示当前环节名。"""
        out = []
        for k, m in enumerate(mods):
            col = b["ink"] if k < j else (b["accent"] if k == j else b["line"])
            out.append(f'tl.set("#fb-{m["code"]}",{{backgroundColor:"{col}"}},{t:.3f});'
                       f'tl.set("#fl-{m["code"]}",{{opacity:{1 if k == j else 0}}},{t:.3f});')
        return "".join(out)
    if seg is None:
        gjs = (f'tl.fromTo("#foot",{{opacity:0}},{{opacity:1,duration:.6}},0.1);'
               + "".join(state(j, max(0.0, m["start"])) for j, m in enumerate(mods)) + extra_js)
    else:
        gjs = f'tl.set("#foot",{{opacity:1}},0);' + state(seg, 0.0)
    return f"""<!doctype html>
<html lang="zh">
<head>
<meta charset="UTF-8" />
{'<base href="../">' if seg is not None else ''}
<meta name="viewport" content="width={W}, height={H}" />
<title>{esc(u["_course"]["title"])} · 第 {u["lesson"]} 课</title>
<script src="assets/vendor/gsap.min.js"></script>
<style>
{fonts_css()}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:{W}px; height:{H}px; overflow:hidden; background:{b["bg"]}; }}
#root {{ position:relative; width:{W}px; height:{H}px; overflow:hidden; background:{b["bg"]}; }}
.clip {{ position:absolute; }}
#foot {{ display:flex; align-items:center; justify-content:space-between; padding:0 80px; border-top:2px solid {b["line"]};
  background:{b["bg"]}; font:500 22px "Brand En","Brand Sans"; color:{b["muted"]}; }}
#foot b {{ color:{b["ink"]}; font-weight:700; }}
.fr {{ display:flex; align-items:center; gap:14px; }}
.flabs {{ position:relative; width:220px; height:30px; }}
.flab {{ position:absolute; right:0; top:0; white-space:nowrap; opacity:0; color:{b["ink"]}; font-weight:600; }}
.fbar {{ width:46px; height:6px; border-radius:3px; background:{b["line"]}; display:block; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DS:.3f}" data-width="{W}" data-height="{H}">
{hosts}
<div id="foot" class="clip" style="left:0;top:{H - 56}px;width:{W}px;height:56px" data-start="0" data-duration="{DS:.3f}" data-track-index="40">
  <span>{(f'<b>{esc(u["_course"]["brand"])}</b> · ') if u["_course"].get("brand") else ""}<b>{esc(u["_course"]["title"])}</b> · L{u["lesson"]:02d} {esc(u["title"])}</span><span class="fr"><span class="flabs">{labels}</span>{bars}</span>
</div>
{audio}
</div>
<script>
(function(){{
const tl = gsap.timeline({{ paused: true }});
{gjs}
window.__timelines["main"] = tl;
}})();
</script>
</body>
</html>
"""


def next_lesson(root: Path, lesson: int) -> dict | None:
    """在 units/*/prod/cues.json 里找下一课（lesson + 1），给行动清单的“下一课”预告条用。"""
    for p in sorted((root / "units").glob("*/prod/cues.json")):
        c = lib.read_json(p)
        if c.get("lesson") == lesson + 1:
            return {"lesson": c["lesson"], "title": c["title"], "title_en": c["title_en"]}
    return None


def _script_meta(root: Path = lib.ROOT) -> tuple[dict, dict, dict]:
    import importlib.util
    for cand in (root / "data" / "script_src.py", lib.DATA / "script_src.py"):
        if cand.exists():
            spec = importlib.util.spec_from_file_location("script_src_dyn", cand)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                try:
                    spec.loader.exec_module(mod)
                finally:
                    if sys.path and sys.path[0] == str(Path(__file__).resolve().parent):
                        sys.path.pop(0)
                return getattr(mod, "COURSE", {}), getattr(mod, "CAST", {}), getattr(mod, "IMAGES", {})
    return {"title": "Course", "title_en": "Course", "brand": "Studio"}, {}, {}


def build(uid: str, root: Path = lib.ROOT, course: dict | None = None, cast: dict | None = None) -> Path:
    prod = root / "units" / uid / "prod"
    u = lib.read_json(prod / "timeline.json")
    comp = prod / "comp"
    (comp / "compositions").mkdir(parents=True, exist_ok=True)
    if course is None or cast is None:
        c0, k0, _ = _script_meta(root)
        course, cast = course or c0, cast or k0
    if cast is None:
        cast = {}
    imgs = root / "shared" / "storyboard" / "images.json"
    briefs = {k: v["brief"] for k, v in lib.read_json(imgs).items()} if imgs.exists() else {}
    cast = cast or {}
    if not cast:
        cast = _script_meta(root)[1]
    stage(u, comp, root, cast, course)
    b = brand(root)
    trk = iter(range(100, 10000))
    qz = [c for c in u["cues"] if c["kind"] == "QZ"]
    qpath = root / "data" / "questions.json"
    u.update(_brand={**B_DEFAULT, **b}, _course=course, _trk=lambda: next(trk), _next=next_lesson(root, u["lesson"]),
             _qz={c["id"]: {"k": k + 1, "n": len(qz), "questions": c["questions"]} for k, c in enumerate(qz)},
             _qs=lib.read_json(qpath) if qpath.exists() else {}, _pip=teacher_pip.load(u["unit"], root))

    hosts = []
    for k, m in enumerate(u["modules"]):
        mid = build_module(u, m, comp, cast, briefs)
        hosts.append(f'<div id="{mid}" data-composition-id="{mid}" data-composition-src="compositions/{mid}.html" '
                     f'data-start="{m["start"]:.3f}" data-duration="{m["end"] - m["start"]:.3f}" data-track-index="{10 + k}" '
                     f'data-width="{W}" data-height="{H}"></div>')
    auds, duck, audio_list = [], [], []
    for c in u["cues"]:
        for s in c.get("audio", []):
            if (comp / "assets" / "audio" / f"{s}.mp3").exists():
                audio_list.append((f"assets/audio/{s}.mp3", round(c["start"], 3), 1.0))
                auds.append(f'<audio id="au-{c["id"]}" src="assets/audio/{s}.mp3" data-start="{c["start"]:.3f}" '
                            f'data-duration="{c["speech"]:.3f}" data-track-index="{next(trk)}" data-volume="1"></audio>')
                duck.append((c["start"], c["start"] + c["speech"]))
    D = u["duration"]
    merged = []
    for a, bb in sorted(duck):
        if merged and a - merged[-1][1] < 1.2:
            merged[-1][1] = max(merged[-1][1], bb)
        else:
            merged.append([a, bb])
    hi, lo = 0.11, 0.03
    duck_js = ""
    if (comp / "assets" / "audio" / "bgm_loop.mp3").exists():
        auds.append(f'<audio id="bgm" src="assets/audio/bgm_loop.mp3" data-start="0" data-duration="{D:.3f}" '
                    f'data-track-index="{next(trk)}" data-volume="1"></audio>')
        duck_js = f'const bgm=document.getElementById("bgm");tl.set(bgm,{{volume:{hi}}},0);' + "".join(
            f'tl.to(bgm,{{volume:{lo},duration:.25}},{max(0, a - 0.25):.3f});tl.to(bgm,{{volume:{hi},duration:.6}},{bb + 0.15:.3f});'
            for a, bb in merged)
    (comp / "index.html").write_text(page(u, b, "\n".join(hosts), "\n".join(auds), 0.0, D, duck_js, None), encoding="utf-8")
    segs = []
    for k, m in enumerate(u["modules"]):
        last = k == len(u["modules"]) - 1
        f0 = round(m["start"] * FPS) if k else 0
        f1 = round(D * FPS) if last else round(m["end"] * FPS)
        s0, s1 = (0.0 if k == 0 else m["start"]), (D if last else m["end"])
        n_render = math.ceil((s1 - s0) * FPS - 1e-6) + 2
        DS = n_render / FPS - 0.0005
        lead = round(m["start"] - s0, 3)
        h = (f'<div id="mod-{m["code"]}" data-composition-id="mod-{m["code"]}" data-composition-src="compositions/mod-{m["code"]}.html" '
             f'data-start="{lead:.3f}" data-duration="{m["end"] - m["start"]:.3f}" data-track-index="10" data-width="{W}" data-height="{H}"></div>')
        (comp / "segs").mkdir(exist_ok=True)       # 分段页放子目录：根目录只留一个 index.html 入口，<base> 让相对路径仍从工程根解析
        (comp / "segs" / f"seg-{m['code']}.html").write_text(page(u, b, h, "", f0 / FPS, DS, "", k), encoding="utf-8")
        segs.append({"code": m["code"], "file": f"segs/seg-{m['code']}.html", "f0": f0, "f1": f1, "len": n_render})
    used = {i for c in u["cues"] for i in c.get("img", []) if i} | {v["avatar_img"] for v in cast.values() if v.get("avatar_img")}
    if u.get("dialogue") and u["dialogue"].get("img"):
        used.add(u["dialogue"]["img"])
    missing = [f"配图 {k}" for k in sorted(used) if not (comp / "assets" / "img" / f"{k}.jpg").exists()]
    if u["_pip"]:
        missing += [f"讲师小窗 {r['stem']}" for r in u["_pip"] if not (comp / "assets" / "clips" / f"{r['stem']}.webm").exists()]
    else:
        missing += [f"讲师视频 {c['audio'][0]}" for c in u["cues"] if c["kind"] == "AV"
                    and not (comp / "assets" / "clips" / f"{c['audio'][0]}.webm").exists()]
    lib.write_json(comp / "segments.json", {"fps": FPS, "frames": round(D * FPS), "segments": segs, "missing": missing,
                                            "audio": [{"src": s, "start": t, "vol": v} for s, t, v in audio_list],
                                            "duck": merged, "bgm": [hi, lo], "duration": D})
    (comp / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": "compositions", "components": "compositions/components",
                                                                 "assets": "assets"}, "media": {"autoProxy": True}}, indent=2),
                                           encoding="utf-8")
    lib.write_json(comp / "meta.json", {"id": f"course-{uid}", "name": f"{course['title']} 第 {u['lesson']} 课"})
    (comp / "package.json").write_text(json.dumps({"name": f"course-{uid}".lower(), "private": True, "type": "module"}, indent=2),
                                       encoding="utf-8")
    return comp


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = build(sys.argv[1])
    print(f"已生成 {out}")
