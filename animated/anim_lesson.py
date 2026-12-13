# -*- coding: utf-8 -*-
"""通用动画课生成器：按 units/<课时>/prod/timeline.json 生成“墨绿讲台”动画版合成 animated/u<课时>-anim/。

用法：python animated/anim_lesson.py <课时 id> [--clips]     --clips 时先从绿幕原片抠讲师素材
- 时间严格按 timeline（互动题暂停点、播放器字幕不受影响），不烧录字幕；
- 讲师：开场 / 结尾段（AV）用无框融入的胸像，其余讲解时间用右上角脸部特写圆章（不露手、不挡内容）；
- 讲解段按版式生成：callout 定义 / inquiry 邮件 / compare 对比 / flow 流程 / examples 例句 / term 术语 / chips 风险阶梯；
- 对话：title 引入（场景图 + 注意听）、listen 只听（头像 + 声波，不出台词）、chat 回顾（通话记录逐条点亮）；
- 第 6 课另有专门的航线长卷版本（build_l6_html.py），不用本脚本。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LEAD = 0.08                     # 视频解码迟到约 2 帧：提前 0.08 秒开始
FACE = "crop=340:340:792:100"   # 讲解圆章：脸部特写（手不入画）
BUST = "crop=620:740:650:90"    # 开场 / 结尾：半身（头顶到手下方，露出手和平板；无框融入，底部渐隐）
GHOST = {"1": "INQUIRY", "2": "INCOTERMS", "3": "PAYMENT"}   # 背景浮雕大字，跟课时主题走
KEY = "chromakey=0x00B140:0.12:0.08,despill=type=green,format=yuva420p"
WHO = {"carter": ("卡特先生", "汉堡采购商", "CAST-carter"), "lin": ("小林", "外贸业务员", "CAST-lin")}


def esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _course_meta() -> tuple[str, str, str]:
    brand, title, teacher = "Studio", "Digital Human Course", "AI 讲师"
    src_py = ROOT / "data" / "script_src.py"
    if src_py.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("script_src_anim", src_py)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(ROOT / "tools"))
            try:
                spec.loader.exec_module(mod)
            finally:
                if sys.path and sys.path[0] == str(ROOT / "tools"):
                    sys.path.pop(0)
            c = getattr(mod, "COURSE", {})
            cast = getattr(mod, "CAST", {})
            brand = c.get("brand") or brand
            title = c.get("title") or title
            teacher = cast.get("teacher", {}).get("name") or teacher
    return brand, title, teacher


def load(uid: str):
    tl = json.loads((ROOT / "units" / uid / "prod" / "timeline.json").read_text(encoding="utf-8"))
    q = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
    jobs = [j for j in json.loads((ROOT / "shared" / "clips" / "pip_jobs.json").read_text(encoding="utf-8"))["jobs"] if j["unit"] == uid]
    ol = json.loads((ROOT / "data" / "outline.json").read_text(encoding="utf-8"))
    return tl, q, jobs, ol


def teacher_segments(tl: dict, jobs: list) -> list:
    """把讲师出镜时间切成段：AV 段 → 胸像，其余 → 圆章；每段落在某个原片任务里（考虑补片的 visible_from）。"""
    av = [(c["start"], c["start"] + c["speech"] + 0.25) for c in tl["cues"] if c["kind"] == "AV"]
    segs = []
    for j in jobs:
        a0, b0 = j.get("visible_from", j["start"]), j["end"]
        cuts = sorted({a0, b0} | {x for r in av for x in r if a0 < x < b0})
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 0.2:
                continue
            mid = (a + b) / 2
            kind = "bust" if any(r[0] - 0.05 <= mid <= r[1] for r in av) else "face"
            segs.append({"job": j["stem"], "jstart": j["start"], "a": round(a, 3), "b": round(b, 3), "kind": kind})
    return segs


def make_clips(uid: str, out: Path, jobs: list) -> None:
    (out / "assets" / "clips").mkdir(parents=True, exist_ok=True)
    for j in jobs:
        raw = ROOT / "shared" / "clips" / "raw" / f"{j['stem']}.mp4"
        for kind, crop in (("face", FACE), ("bust", BUST)):
            dst = out / "assets" / "clips" / f"{j['stem']}-{kind}.webm"
            if dst.exists():
                continue
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-an", "-vf", f"{crop},{KEY}", "-c:v", "libvpx-vp9",
                            "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28", "-auto-alt-ref", "0", str(dst)], check=True)


def stage_assets(out: Path, uid: str = "") -> None:
    a = out / "assets"
    for sub in ("vendor", "fonts", "img"):
        (a / sub).mkdir(parents=True, exist_ok=True)
    s6 = HERE / "l6-full" / "assets"
    shutil.copy2(s6 / "vendor" / "gsap.min.js", a / "vendor" / "gsap.min.js")
    shutil.copy2(s6 / "grain.png", a / "grain.png")
    make_ghost(GHOST.get(uid, "INCOTERMS"), a / "ghost.png")
    shutil.copy2(s6 / "fonts" / "inter.woff2", a / "fonts" / "inter.woff2")
    for p in (ROOT / "shared" / "storyboard").glob("*.png"):
        dst = a / "img" / f"{p.stem}.jpg"
        if not dst.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-vf", "scale=1280:-2", "-q:v", "3", str(dst)], check=True)
    for f in ("hyperframes.json", "package.json"):
        shutil.copy2(HERE / "l6-full" / f, out / f)


def make_ghost(word: str, dst: Path) -> None:
    """背景浮雕大字：米白、几乎透明（与第 6 课样片同参数），每课换成本课主题词。"""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(os.environ.get("COURSE_FONT_SERIF", "C:/Windows/Fonts/NotoSerif-Bold.ttf"), 400)  # 非 Windows 机器设 COURSE_FONT_SERIF
    w = int(font.getlength(word) + 0.06 * 400 * (len(word) - 1)) + 40
    im = Image.new("RGBA", (w, 460), (241, 235, 221, 0))
    d, x = ImageDraw.Draw(im), 20
    for ch in word:
        d.text((x, 0), ch, font=font, fill=(241, 235, 221, 7))
        x += font.getlength(ch) + 0.06 * 400
    im.save(dst)


def subset_fonts(out: Path) -> None:
    from fontTools import subset
    html = (out / "index.html").read_text(encoding="utf-8")
    chars = "".join(sorted(set(html))) + "，。：；、·“”≠+-—0123456789/?？%<>"
    src = {"serif-700": "NotoSerifSC-Bold.otf", "serif-400": "NotoSerifSC-Regular.otf", "sans-700": "NotoSansSC-Bold.otf", "sans-400": "NotoSansSC-Regular.otf"}
    for name, f in src.items():
        o = subset.Options(); o.flavor = "woff2"; o.layout_features = ["*"]
        font = subset.load_font(str(ROOT / "assets" / "fonts" / f), o)
        s = subset.Subsetter(o); s.populate(text=chars); s.subset(font)
        subset.save_font(font, str(out / "assets" / "fonts" / f"{name}.woff2"), o)


CSS = """
@font-face { font-family:"BrandSerif"; src:url("assets/fonts/serif-700.woff2") format("woff2"); font-weight:700; }
@font-face { font-family:"BrandSerif"; src:url("assets/fonts/serif-400.woff2") format("woff2"); font-weight:400; }
@font-face { font-family:"BrandSans"; src:url("assets/fonts/sans-400.woff2") format("woff2"); font-weight:400; }
@font-face { font-family:"BrandSans"; src:url("assets/fonts/sans-700.woff2") format("woff2"); font-weight:700; }
@font-face { font-family:"Inter"; src:url("assets/fonts/inter.woff2") format("woff2"); font-weight:100 900; }
:root { --bg:#16211C; --bg2:#1E2B25; --ink:#F1EBDD; --mute:#A9B0A8; --brass:#D2AB63; --jade:#7DB59A; --red:#C96A4F; --card:#22322B; }
* { margin:0; padding:0; box-sizing:border-box; }
html, body { margin:0; width:1920px; height:1080px; overflow:hidden; background:var(--bg); }
#root { position:relative; width:100%; height:100%; overflow:hidden; background:var(--bg); color:var(--ink); font-family:"BrandSans","Inter",sans-serif; }
.layer { position:absolute; inset:0; }
#glow { position:absolute; left:960px; top:520px; width:1800px; height:1800px; margin:-900px 0 0 -900px; border-radius:50%; background:radial-gradient(circle, rgba(210,171,99,.18), rgba(210,171,99,0) 60%); }
#ghost { position:absolute; left:-200px; top:230px; width:2400px; }
#grain { position:absolute; inset:-40px; background-image:url("assets/grain.png"); opacity:.07; mix-blend-mode:overlay; }
#vig { position:absolute; inset:0; background:radial-gradient(130% 110% at 50% 45%, rgba(0,0,0,0) 55%, rgba(5,9,7,.55) 100%); }
#hud { position:absolute; left:72px; right:72px; top:44px; display:flex; justify-content:space-between; align-items:center; }
#hud .b { display:flex; align-items:baseline; gap:18px; } #hud .b b { font:700 32px "BrandSerif"; letter-spacing:.06em; }
#hud .b i { display:block; width:28px; height:2px; background:var(--brass); align-self:center; } #hud .b span { font:400 24px "BrandSans"; color:var(--mute); }
#hud .m { display:flex; align-items:center; gap:18px; font:700 26px "BrandSerif"; }
#hud .m .bars { display:flex; gap:8px; } #hud .m .bars i { display:block; width:44px; height:4px; background:rgba(241,235,221,.2); } #hud .m .bars i.on { background:var(--brass); }
.kick { font:700 26px "BrandSans"; color:var(--brass); letter-spacing:.12em; }
.sc { position:absolute; inset:0; }
/* 讲师 */
.bust { position:absolute; right:110px; top:120px; width:744px; height:888px; }
.bust video { position:absolute; left:0; bottom:0; width:744px; height:888px;
  -webkit-mask-image:linear-gradient(to bottom, #000 70%, rgba(0,0,0,.55) 85%, transparent 98%); mask-image:linear-gradient(to bottom, #000 70%, rgba(0,0,0,.55) 85%, transparent 98%); }
.bglow { position:absolute; right:40px; top:100px; width:880px; height:880px; border-radius:50%; background:radial-gradient(circle, rgba(210,171,99,.34), rgba(210,171,99,0) 60%); }
.plate { position:absolute; right:900px; top:640px; padding-left:16px; border-left:3px solid var(--brass); }
.plate b { display:block; font:700 34px "BrandSerif"; } .plate span { display:block; font:400 24px "BrandSans"; color:var(--mute); margin-top:4px; }
.plate em { display:inline-block; margin-top:8px; font:700 20px "BrandSans"; font-style:normal; color:var(--bg); background:#D9D3C4; padding:2px 10px; }
#med { position:absolute; left:1660px; top:112px; width:188px; height:188px; }
#med .disc { position:absolute; inset:0; border-radius:50%; background:radial-gradient(circle at 50% 35%, #31443B, #1E2B25 75%); box-shadow:0 18px 40px rgba(0,0,0,.45); }
#med video { position:absolute; inset:5px; width:178px; height:178px; border-radius:50%; object-fit:cover; }
#med .ring { position:absolute; inset:0; border-radius:50%; border:4px solid var(--brass); }
#med .tag { position:absolute; left:50%; top:196px; width:260px; margin-left:-130px; text-align:center; font:700 22px "BrandSans"; }
#med .tag em { font-style:normal; color:var(--brass); margin-left:8px; font-weight:400; }
/* 章节页 */
.div { position:absolute; inset:0; background:var(--bg); }
.div .no { position:absolute; left:150px; top:330px; font:700 260px/1 "Inter"; color:var(--brass); }
.div .t { position:absolute; left:640px; top:380px; } .div .t b { display:block; font:700 104px "BrandSerif"; }
.div .t span { display:block; font:400 40px "Inter"; color:var(--mute); margin-top:12px; letter-spacing:.06em; }
.div .ln { position:absolute; left:640px; top:640px; width:900px; height:3px; background:var(--brass); transform-origin:0 50%; }
/* 开场 */
.intro .txt { position:absolute; left:150px; top:170px; width:880px; }
.intro h1 { font:700 72px/1.25 "BrandSerif"; margin-top:20px; }
.intro .en { font:500 36px "Inter"; color:var(--mute); margin-top:14px; }
.intro .learn { margin-top:40px; width:600px; } .intro .learn p { font:700 24px "BrandSans"; color:var(--brass); letter-spacing:.1em; }
.intro .learn li { list-style:none; font:400 32px "BrandSans"; padding:9px 0; border-bottom:1px solid rgba(241,235,221,.14); }
.intro .learn li b { font-weight:700; margin-right:14px; color:var(--brass); }
/* 定义 */
.bgimg { position:absolute; inset:-40px; } .bgimg img { width:100%; height:100%; object-fit:cover; filter:brightness(.34) saturate(.8); }
.callout .t { position:absolute; left:150px; top:330px; width:1400px; }
.callout h2 { font:700 96px/1.3 "BrandSerif"; margin-top:22px; } .callout h2 em { font-style:normal; color:var(--brass); }
.callout .en { font:500 38px "Inter"; color:#D9D5CB; margin-top:26px; }
/* 邮件 */
.mail { position:absolute; left:150px; top:190px; width:1380px; background:#F1EBDD; color:#1B1F1D; box-shadow:0 30px 70px rgba(0,0,0,.4); }
.mail .bar { height:46px; background:#E2DACA; display:flex; gap:10px; align-items:center; padding-left:22px; } .mail .bar i { width:13px; height:13px; border-radius:50%; background:#C9BFA9; }
.mail .hd { padding:16px 40px; line-height:1.5; border-bottom:1px solid #DDD3C2; font:500 28px "Inter"; color:#6C736E; } .mail .hd b { color:#1B1F1D; }
.mail .bd { padding:26px 40px 34px; } .mail .bd p { font:500 40px/1.6 "Inter"; }
.mail mark { background:linear-gradient(transparent 55%, rgba(210,171,99,.75) 55%); background-size:0% 100%; background-repeat:no-repeat; color:inherit; }
.mail-k { position:absolute; left:150px; top:140px; }
/* 对比 */
.cmp { position:absolute; left:150px; top:250px; width:1400px; display:flex; gap:60px; align-items:stretch; }
.cmp .c { flex:1; padding:46px 50px; background:var(--card); border-top:6px solid var(--jade); min-height:420px; }
.cmp .c.r { border-top-color:var(--red); } .cmp .c b { display:block; font:700 72px "BrandSerif"; } .cmp .c span { display:block; font:400 34px/1.55 "BrandSans"; color:#D9D5CB; margin-top:26px; }
.cmp .vs { align-self:center; font:700 64px "Inter"; color:var(--brass); }
/* 流程 */
.flow { position:absolute; left:150px; top:330px; width:1400px; display:flex; justify-content:space-between; }
.flow .st { width:330px; text-align:left; position:relative; } .flow .n { width:96px; height:96px; border-radius:50%; border:3px solid rgba(241,235,221,.3); display:grid; place-items:center; font:700 44px "Inter"; color:var(--mute); background:var(--bg); position:relative; z-index:2; }
.flow .st.on .n { background:var(--brass); border-color:var(--brass); color:#1B1F1D; }
.flow .st b { display:block; font:700 40px/1.3 "BrandSerif"; margin-top:28px; white-space:nowrap; } .flow .st span { display:block; font:500 26px "Inter"; color:var(--mute); margin-top:10px; }
.flow .ln { position:absolute; left:48px; right:250px; top:46px; height:4px; background:rgba(241,235,221,.15); } .flow .ln i { display:block; height:100%; background:var(--brass); transform-origin:0 50%; }
/* 例句 */
.ex { position:absolute; left:150px; top:220px; width:1400px; } .ex .row { padding:24px 0 24px 30px; border-left:5px solid rgba(241,235,221,.15); margin-bottom:22px; }
.ex .row.on { border-left-color:var(--brass); } .ex .row b { display:block; font:600 44px/1.4 "Inter"; } .ex .row span { display:block; font:400 32px "BrandSans"; color:var(--mute); margin-top:6px; }
/* 术语 */
.term .abbr { position:absolute; left:150px; top:200px; font:700 240px/1 "Inter"; letter-spacing:.02em; }
.term .zh { position:absolute; left:160px; top:470px; font:700 80px "BrandSerif"; color:var(--brass); } .term .en { position:absolute; left:164px; top:580px; font:500 40px "Inter"; color:var(--mute); }
.term .pts { position:absolute; left:900px; top:260px; width:640px; } .term .pts p { font:400 34px/1.6 "BrandSans"; padding:18px 0 18px 28px; border-left:4px solid var(--brass); margin-bottom:22px; background:rgba(34,50,43,.6); }
/* 风险阶梯 */
.lad { position:absolute; left:150px; top:200px; width:1400px; } .lad h3 { font:700 56px "BrandSerif"; margin-top:14px; }
.lad .bars { display:flex; gap:40px; align-items:flex-end; height:440px; margin-top:40px; }
.lad .it { flex:1; display:flex; flex-direction:column; justify-content:flex-end; } .lad .bar { width:100%; transform-origin:50% 100%; }
.lad .it b { display:block; font:700 46px "BrandSerif"; margin-top:22px; } .lad .it span { display:block; font:500 26px "Inter"; color:var(--mute); margin-top:6px; }
/* 练习定格 */
.ck { position:absolute; left:220px; top:170px; width:1360px; padding:50px 60px; background:var(--card); border-top:4px solid var(--brass); }
.ck p.k2 { font:700 28px "BrandSans"; color:var(--brass); letter-spacing:.1em; } .ck h3 { font:700 60px/1.4 "BrandSerif"; margin-top:18px; } .ck .hint { font:400 28px "BrandSans"; color:var(--mute); margin-top:22px; }
/* 对话 */
.dlg .h { position:absolute; left:150px; top:200px; width:1300px; } .dlg .h h2 { font:700 68px/1.35 "BrandSerif"; margin-top:14px; }
.dlg .qx { position:absolute; left:150px; top:560px; padding:22px 30px; border-left:5px solid var(--brass); background:rgba(22,33,28,.85); font:700 52px "BrandSerif"; }
.dlg .qx small { display:block; font:700 26px "BrandSans"; color:var(--brass); letter-spacing:.1em; margin-bottom:8px; }
.lsn { position:absolute; left:150px; top:170px; display:flex; gap:20px; align-items:center; } .lsn b { padding:10px 22px; background:var(--brass); color:#1B1F1D; font:700 30px "BrandSans"; } .lsn span { font:700 30px "Inter"; color:var(--mute); }
.who { position:absolute; top:300px; width:420px; text-align:center; } .who .pf { position:relative; width:300px; height:300px; margin:0 auto; }
.who .pf img { width:300px; height:300px; border-radius:50%; object-fit:cover; display:block; border:5px solid rgba(241,235,221,.4); } .who .pf .on { position:absolute; inset:-14px; border-radius:50%; border:6px solid var(--brass); opacity:0; }
.who b { display:block; font:700 46px "BrandSerif"; margin-top:26px; } .who span { display:block; font:400 28px "BrandSans"; color:var(--mute); margin-top:6px; }
.who .wave { display:flex; justify-content:center; gap:8px; height:60px; margin-top:20px; align-items:center; } .who .wave i { display:block; width:10px; height:60px; background:var(--brass); transform:scaleY(.12); }
.notes { position:absolute; left:150px; top:230px; width:1360px; height:620px; overflow:hidden; }
.note { display:flex; gap:26px; align-items:flex-start; padding:16px 0; border-bottom:1px solid rgba(241,235,221,.12); } .note img { width:74px; height:74px; border-radius:50%; object-fit:cover; flex:none; }
.note .en { font:600 34px/1.35 "Inter"; } .note .zh { font:400 26px "BrandSans"; color:var(--mute); margin-top:4px; } .note.cur .en { color:var(--brass); }
/* 小结 */
.recap .txt { position:absolute; left:150px; top:200px; width:900px; } .recap h2 { font:700 72px/1.35 "BrandSerif"; margin-top:16px; }
.recap ul { list-style:none; margin-top:36px; } .recap li { display:flex; gap:22px; align-items:baseline; padding:16px 0; border-bottom:1px solid rgba(241,235,221,.15); }
.recap li::before { content:"✓"; color:var(--brass); font:700 34px "Inter"; } .recap li b { font:700 36px "BrandSerif"; flex:none; } .recap li span { font:400 30px "BrandSans"; color:#D9D5CB; }
.nextbar { position:absolute; left:150px; top:700px; width:900px; padding:20px 28px; background:#F1EBDD; color:#1B1F1D; display:flex; justify-content:space-between; align-items:baseline; }
.nextbar b { font:700 32px "BrandSerif"; } .nextbar span { font:700 22px "Inter"; color:#6C736E; letter-spacing:.1em; }
"""


def build(uid: str, clips: bool = False) -> Path:
    tl, Q, jobs, OL = load(uid)
    out = HERE / f"u{uid}-anim"
    out.mkdir(parents=True, exist_ok=True)
    stage_assets(out, uid)
    if clips:
        make_clips(uid, out, jobs)
    D = tl["duration"]
    lesson = tl["lesson"]
    mods = tl["modules"]
    cues = tl["cues"]
    html, js = [], []
    hide0 = []                                     # 第 0 秒先隐藏、到点再出现的元素

    def J(s):
        js.append(s)

    def show(sel, a, b=None, fi=.5, fo=.3):
        J(f'tl.set("{sel}", {{ autoAlpha: 0 }}, 0); tl.fromTo("{sel}", {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: {fi}, ease: "power2.out", immediateRender: false }}, {a:.3f});')
        if b is not None:
            J(f'tl.to("{sel}", {{ autoAlpha: 0, duration: {fo}, ease: "power1.in" }}, {b:.3f});')

    def up(sel, t, d=.6, y=40):
        hide0.append(sel)
        J(f'tl.fromTo("{sel}", {{ opacity: 0, y: {y} }}, {{ opacity: 1, y: 0, duration: {d}, ease: "power3.out", immediateRender: false }}, {t:.3f});')

    def spans(c):
        sp = c.get("spans") or [[c["start"], c["start"] + c["speech"]]]
        return [s[0] for s in sp]

    # ---------- 章节页（第 2 个环节起） ----------
    for k, m in enumerate(mods[1:], 2):
        did = f"dv{k}"
        html.append(f'<div class="layer" id="{did}"><div class="div"><p class="no">{k:02d}</p><div class="t"><b>{esc(m["title"])}</b>'
                    f'<span>{esc(m["title_en"].upper())}</span></div><i class="ln"></i></div></div>')
        a = m["start"]
        show(f"#{did}", a, a + 0.75, .25, .3)
        J(f'tl.fromTo("#{did} .no", {{ x: -80, opacity: 0 }}, {{ x: 0, opacity: 1, duration: .5, ease: "power3.out", immediateRender: false }}, {a:.3f});')
        J(f'tl.fromTo("#{did} .t", {{ x: 60, opacity: 0 }}, {{ x: 0, opacity: 1, duration: .5, ease: "power3.out", immediateRender: false }}, {a + .12:.3f});')
        J(f'tl.fromTo("#{did} .ln", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .7, ease: "power3.inOut", immediateRender: false }}, {a + .1:.3f});')
    mstart = {m["start"] for m in mods[1:]}

    def cue_in(c):          # 场景淡入时间：章节开头要等分隔页
        return c["start"] + (1.05 if any(abs(c["start"] - x) < 0.05 for x in mstart) else 0.0)

    av = [c for c in cues if c["kind"] == "AV"]
    anchors = tl["anchors"]
    qn = 0
    listen = [c for c in cues if c["kind"] == "CH" and c["layout"]["type"] == "listen"]
    chat = [c for c in cues if c["kind"] == "CH" and c["layout"]["type"] == "chat"]

    for i, c in enumerate(cues):
        t = c["layout"]["type"]
        cid = "c" + re.sub(r"\W", "_", c["id"])
        a, b = cue_in(c), c["end"]
        L, zh, en = c["layout"], c.get("zh", []), c.get("en", [])
        sp = spans(c)
        if c["kind"] == "AV" and c is av[0]:
            learn = "".join(f'<li id="{cid}l{k}"><b>{esc(r[0].split("：")[0])}</b>{esc(r[0].split("：", 1)[1] if "：" in r[0] else "")}</li>' for k, r in enumerate(tl["recap"]))
            html.append(f'<div class="layer intro" id="{cid}"><div class="bglow"></div><div class="txt"><p class="kick" id="{cid}k">第 {lesson} 课 · 01 {esc(mods[0]["title"])} {esc(mods[0]["title_en"].upper())}</p>'
                        f'<h1 id="{cid}t">{esc(tl["title"]).replace("：", "：<br>", 1) if len(tl["title"]) > 12 else esc(tl["title"])}</h1><p class="en" id="{cid}e">{esc(tl["title_en"])}</p>'
                        f'<div class="learn" id="{cid}w"><p>这一课你会学到</p><ul>{learn}</ul></div></div></div>')
            show(f"#{cid}", 0.2, b - 0.35)
            up(f"#{cid}k", 0.5); up(f"#{cid}t", 0.75, .8, 60); up(f"#{cid}e", 1.15); up(f"#{cid}w", sp[-1] if len(sp) > 1 else 3.0)
            for k in range(len(tl["recap"])):
                up(f"#{cid}l{k}", (sp[-1] if len(sp) > 1 else 3.0) + 0.4 + k * 0.35, .45, 20)
        elif c["kind"] == "AV":
            rows = "".join(f'<li id="{cid}r{k}"><b>{esc(r[0].split("：")[0])}</b><span>{esc(r[0].split("：", 1)[1] if "：" in r[0] else "")}</span></li>' for k, r in enumerate(tl["recap"]))
            nx = next((o for o in OL["lessons"][lesson:lesson + 1]), None)
            nxt = (nx.get("title") or "") if nx else ""
            if nx and nx.get("unit"):
                nxt = json.loads((ROOT / "units" / nx["unit"] / "prod" / "cues.json").read_text(encoding="utf-8"))["title"]
            bar = f'<div class="nextbar" id="{cid}n"><b>下一课：{esc(nxt)}</b><span>NEXT · L{lesson + 1:02d}</span></div>' if nxt else ""
            html.append(f'<div class="layer recap" id="{cid}"><div class="bglow"></div><div class="txt"><p class="kick" id="{cid}k">本课小结</p>'
                        f'<h2 id="{cid}h">记住这几条</h2><ul>{rows}</ul></div>{bar}</div>')
            show(f"#{cid}", a + 0.05)
            up(f"#{cid}k", a + 0.1); up(f"#{cid}h", a + 0.3, .7, 50)
            for k in range(len(tl["recap"])):
                up(f"#{cid}r{k}", a + 0.9 + k * 0.45, .45, 20)
            if bar:
                up(f"#{cid}n", sp[-1] if len(sp) > 1 else a + 4, .6, 30)
        elif t == "callout":
            img = c.get("img") or []
            bg = f'<div class="bgimg" id="{cid}b"><img src="assets/img/{img[0]}.jpg" alt=""></div>' if img else ""
            head = esc(L.get("zh", zh[0] if zh else "")).replace("=", "<em>=</em>")
            html.append(f'<div class="layer sc callout" id="{cid}">{bg}<div class="t"><p class="kick" id="{cid}k">关键概念</p><h2 id="{cid}h">{head}</h2><p class="en" id="{cid}e">{esc(L.get("en", ""))}</p></div></div>')
            show(f"#{cid}", a, b - 0.35)
            if img:
                J(f'tl.fromTo("#{cid}b", {{ scale: 1.1 }}, {{ scale: 1.0, duration: {b - a:.2f}, ease: "none", immediateRender: false }}, {a:.3f});')
            up(f"#{cid}k", a + .1); up(f"#{cid}h", a + .3, .8, 60); up(f"#{cid}e", a + 1.0)
        elif t == "inquiry":
            body = "".join(f"<p>{esc(x)}</p>" for x in L["body"])
            for k, mk in enumerate(L.get("mark", [])):
                body = body.replace(esc(mk), f'<mark id="{cid}m{k}">{esc(mk)}</mark>', 1)
            html.append(f'<div class="layer sc" id="{cid}"><p class="kick mail-k" id="{cid}k">真实场景 · 客户来信</p><div class="mail" id="{cid}w"><div class="bar"><i></i><i></i><i></i></div>'
                        f'<div class="hd"><p>From: <b>{esc(L["sender"])}</b></p><p>Subject: <b>{esc(L["subject"])}</b></p></div><div class="bd">{body}</div></div></div>')
            show(f"#{cid}", a, b - 0.35)
            up(f"#{cid}k", a + .1); up(f"#{cid}w", a + .25, .7, 50)
            marks = L.get("mark", [])
            pts = sp[1:] if len(sp) > 1 else [a + 1.5]
            groups = {}
            for k in range(len(marks)):
                idx = min(len(pts) - 1, k * len(pts) // max(1, len(marks)))
                groups.setdefault(idx, []).append(k)
            when = {k: pts[idx] + 0.4 + 0.7 * n for idx, ks in groups.items() for n, k in enumerate(ks)}
            for k in range(len(marks)):
                tt = when[k]
                J(f'tl.fromTo("#{cid}m{k}", {{ backgroundSize: "0% 100%" }}, {{ backgroundSize: "100% 100%", duration: .45, ease: "power2.out", immediateRender: false }}, {tt:.3f});')
        elif t == "compare":
            l, r = L["left"], L["right"]
            html.append(f'<div class="layer sc" id="{cid}"><div class="cmp"><div class="c" id="{cid}l"><b>{esc(l[0])}</b><span>{esc(l[1])}</span></div><div class="vs" id="{cid}v">VS</div>'
                        f'<div class="c r" id="{cid}r"><b>{esc(r[0])}</b><span>{esc(r[1])}</span></div></div></div>')
            show(f"#{cid}", a, b - 0.35)
            up(f"#{cid}l", sp[0] + .1, .6, 50)
            J(f'tl.set("#{cid}v", {{ opacity: 0 }}, 0); tl.fromTo("#{cid}v", {{ opacity: 0, scale: 1.8 }}, {{ opacity: 1, scale: 1, duration: .35, ease: "power4.in", immediateRender: false }}, {(sp[1] if len(sp) > 1 else a + 2) - .2:.3f});')
            up(f"#{cid}r", (sp[1] if len(sp) > 1 else a + 2) + .1, .6, 50)
        elif t == "flow":
            st = L["steps"]
            items = "".join(f'<div class="st" id="{cid}s{k}"><div class="n">{k + 1}</div><b>{esc(z)}</b><span>{esc(e)}</span></div>' for k, (z, e) in enumerate(st))
            html.append(f'<div class="layer sc" id="{cid}"><p class="kick" style="position:absolute;left:150px;top:200px" id="{cid}k">步骤</p><div class="flow"><div class="ln"><i id="{cid}ln"></i></div>{items}</div></div>')
            show(f"#{cid}", a, b - 0.35)
            up(f"#{cid}k", a + .1)
            J(f'tl.set("#{cid}ln", {{ scaleX: 0 }}, 0);')
            for k in range(len(st)):
                tt = sp[k] if k < len(sp) else sp[-1] + (k - len(sp) + 1) * 1.5
                up(f"#{cid}s{k}", tt + .05, .55, 30)
                J(f'tl.fromTo("#{cid}s{k} .n", {{ backgroundColor: "#16211C", borderColor: "rgba(241,235,221,.3)", color: "#A9B0A8" }}, {{ backgroundColor: "#D2AB63", borderColor: "#D2AB63", color: "#1B1F1D", duration: .3, immediateRender: false }}, {tt + .3:.3f});')
                J(f'tl.to("#{cid}ln", {{ scaleX: {(k) / max(1, len(st) - 1):.3f}, duration: .6, ease: "power2.inOut" }}, {tt:.3f});')
        elif t == "examples":
            rows = "".join(f'<div class="row" id="{cid}r{k}"><b>{esc(e_)}</b><span>{esc(z_)}</span></div>' for k, (e_, z_) in enumerate(L["rows"]))
            html.append(f'<div class="layer sc" id="{cid}"><p class="kick" style="position:absolute;left:150px;top:150px" id="{cid}k">可以直接用的句子</p><div class="ex">{rows}</div></div>')
            show(f"#{cid}", a, b - 0.35)
            up(f"#{cid}k", a + .1)
            for k in range(len(L["rows"])):
                tt = sp[k] if k < len(sp) else sp[-1] + 1.0
                up(f"#{cid}r{k}", tt, .55, 30)
        elif t == "term":
            pts = "".join(f'<p id="{cid}p{k}">{esc(x)}</p>' for k, x in enumerate(zh[1:]))
            html.append(f'<div class="layer sc term" id="{cid}"><p class="abbr" id="{cid}a">{esc(L["abbr"])}</p><p class="zh" id="{cid}z">{esc(L["zh"])}</p><p class="en" id="{cid}e">{esc(L["en"])}</p><div class="pts">{pts}</div></div>')
            show(f"#{cid}", a, b - 0.35)
            J(f'tl.set("#{cid}a", {{ opacity: 0 }}, 0); tl.fromTo("#{cid}a", {{ opacity: 0, y: 60, filter: "blur(12px)" }}, {{ opacity: 1, y: 0, filter: "blur(0px)", duration: .8, ease: "power4.out", immediateRender: false }}, {a + .2:.3f});')
            up(f"#{cid}z", a + .9, .6, 30); up(f"#{cid}e", a + 1.2, .5, 20)
            for k in range(len(zh) - 1):
                up(f"#{cid}p{k}", sp[k + 1] if k + 1 < len(sp) else a + 3 + k, .5, 25)
        elif t == "chips":
            its = L["items"]
            cols = ["#7DB59A", "#D2AB63", "#C96A4F", "#C96A4F"]
            hs = [0.35, 0.65, 1.0, 1.0]
            items = "".join(f'<div class="it" id="{cid}i{k}"><div class="bar" id="{cid}b{k}" style="height:{int(300 * hs[k])}px;background:{cols[k]}"></div><b>{esc(z)}</b><span>{esc(e)}</span></div>' for k, (z, e) in enumerate(its))
            html.append(f'<div class="layer sc" id="{cid}"><div class="lad"><p class="kick" id="{cid}k">{esc(L.get("kicker", ""))}</p><h3 id="{cid}h">风险从低到高</h3><div class="bars">{items}</div></div></div>')
            show(f"#{cid}", a, b - 0.35)
            up(f"#{cid}k", a + .1); up(f"#{cid}h", a + .3)
            for k in range(len(its)):
                tt = sp[k] if k < len(sp) else sp[-1] + 1
                up(f"#{cid}i{k}", tt, .5, 20)
                J(f'tl.fromTo("#{cid}b{k}", {{ scaleY: 0 }}, {{ scaleY: 1, duration: .7, ease: "power3.out", immediateRender: false }}, {tt:.3f});')
        elif t == "quiz_intro":
            an = anchors[qn]; qn += 1
            stem = Q[an["questions"][0]]["stem"]["zh"]
            hold_end = next(x["end"] for x in cues[i:] if x["kind"] == "QZ")
            html.append(f'<div class="layer sc" id="{cid}"><div class="ck"><p class="k2">随堂练习 {qn} / {len(anchors)}</p><h3>{esc(stem)}</h3><p class="hint">视频已暂停，在下方作答</p></div></div>')
            show(f"#{cid}", a - 0.05, hold_end - 0.35, .45, .3)
            J(f'tl.fromTo("#{cid} .ck", {{ y: 50 }}, {{ y: 0, duration: .55, ease: "power3.out", immediateRender: false }}, {a - .05:.3f});')
        elif t == "title" and c is cues[[x["id"] for x in cues].index(c["id"])] and "Review" in L.get("kicker", ""):
            notes = "".join(f'<div class="note" id="{cid}n{k}"><img src="assets/img/{WHO[x["who"]][2]}.jpg" alt=""><div><p class="en">{esc(x["en"][0])}</p><p class="zh">{esc(x["zh"][0])}</p></div></div>'
                            for k, x in enumerate(chat))
            end = chat[-1]["end"] if chat else b
            html.append(f'<div class="layer sc" id="{cid}"><p class="kick" style="position:absolute;left:150px;top:150px" id="{cid}k">再看一遍对话 · 通话记录</p><div class="notes">{notes}</div></div>')
            show(f"#{cid}", a - 0.1, end - 0.35)
            up(f"#{cid}k", a)
            rev = [[x["start"], x["start"] + x["speech"]] for x in chat]
            for k, (s0, _) in enumerate(rev):
                up(f"#{cid}n{k}", s0 - 0.15, .45, 0)
            J(f'(() => {{ const R = {json.dumps(rev)}; const ns = [...document.querySelectorAll("#{cid} .note")]; '
              f'tl.to({{}}, {{ duration: {end - a:.2f}, ease: "none", onUpdate() {{ const t = {a:.3f} + this.time(); let k = -1; R.forEach((x, i) => {{ if (t >= x[0] - 0.15) k = i; }}); ns.forEach((n, i) => n.classList.toggle("cur", i === k)); }} }}, {a:.3f}); }})();')
        elif t == "title":
            img = c.get("img") or []
            bg = f'<div class="bgimg" id="{cid}b"><img src="assets/img/{img[0]}.jpg" alt=""></div>' if img else ""
            q = zh[1].split("：", 1)[-1] if len(zh) > 1 else ""
            end = listen[-1]["end"] if listen else b
            pf = "".join(f'<div class="who" id="{cid}w{w}" style="left:{430 if w == "carter" else 1070}px"><div class="pf"><img src="assets/img/{WHO[w][2]}.jpg" alt=""><i class="on" id="{cid}o{w}"></i></div>'
                         f'<b>{WHO[w][0]}</b><span>{WHO[w][1]}</span><div class="wave" id="{cid}v{w}">{"<i></i>" * 7}</div></div>' for w in ("carter", "lin"))
            html.append(f'<div class="layer sc dlg" id="{cid}">{bg}<div class="h" id="{cid}h"><p class="kick">{esc(L.get("kicker", "情景对话"))}</p><h2>{esc(zh[0] if zh else "")}</h2></div>'
                        + (f'<div class="qx" id="{cid}q"><small>注意听</small>{esc(q)}</div>' if q else "")
                        + f'<div class="lsn" id="{cid}l"><b>只听 · Listen only</b><span id="{cid}c">1 / {len(listen)}</span></div>{pf}</div>')
            show(f"#{cid}", a, end - 0.35)
            if img:
                J(f'tl.fromTo("#{cid}b", {{ scale: 1.08 }}, {{ scale: 1.0, duration: {end - a:.2f}, ease: "none", immediateRender: false }}, {a:.3f});')
            up(f"#{cid}h", a + .15, .7, 40)
            if q:
                up(f"#{cid}q", (sp[1] if len(sp) > 1 else a + 3) - .1, .6, 0)
            J(f'tl.to(["#{cid}h", "#{cid}q"], {{ opacity: 0, duration: .5 }}, {b - .55:.3f});')
            if listen:
                l0 = listen[0]["start"]
                for s_ in (f"#{cid}l", f"#{cid}wcarter", f"#{cid}wlin"):
                    up(s_, l0 - .35, .6, 40)
                talk = [[x["who"], x["start"], x["start"] + x["speech"]] for x in listen]
                J(f'(() => {{ const T = {json.dumps(talk)}; const wv = {{ carter: [...document.querySelectorAll("#{cid}vcarter i")], lin: [...document.querySelectorAll("#{cid}vlin i")] }}; '
                  f'const on = {{ carter: document.getElementById("{cid}ocarter"), lin: document.getElementById("{cid}olin") }}; const nn = document.getElementById("{cid}c"); '
                  f'tl.to({{}}, {{ duration: {end - l0 + .4:.2f}, ease: "none", onUpdate() {{ const t = {l0 - .4:.3f} + this.time(); let cur = null, idx = 0; '
                  f'T.forEach((x, i) => {{ if (t >= x[1] - 0.1 && t <= x[2] + 0.15) {{ cur = x[0]; idx = i; }} else if (t > x[2]) idx = Math.min(T.length - 1, i + 1); }}); '
                  f'for (const k of ["carter", "lin"]) {{ on[k].style.opacity = cur === k ? 1 : 0; wv[k].forEach((b, j) => {{ const v = cur === k ? 0.25 + 0.75 * Math.abs(Math.sin(t * (7 + j * 1.7) + j * 1.3)) : 0.12; b.style.transform = `scaleY(${{v.toFixed(3)}})`; }}); }} '
                  f'const lb = `${{idx + 1}} / ${{T.length}}`; if (nn.textContent !== lb) nn.textContent = lb; }} }}, {l0 - .4:.3f}); }})();')

    # ---------- 讲师：胸像 / 圆章 ----------
    segs = teacher_segments(tl, jobs)
    bust_html, face_vids = [], []
    for k, s in enumerate(segs):
        vs, ms = max(0.0, s["a"] - LEAD), round(s["a"] - s["jstart"], 3)
        dur = round(s["b"] - s["a"], 3)
        src = f'assets/clips/{s["job"]}-{s["kind"]}.webm'
        if s["kind"] == "bust":
            bid = f"bust{k}"
            bust_html.append(f'<div class="layer" id="{bid}" data-layout-allow-overlap data-layout-allow-occlusion><div class="bust"><video id="{bid}v" class="clip" src="{src}" muted playsinline '
                             f'data-start="{vs:.3f}" data-duration="{dur + LEAD:.3f}" data-media-start="{ms:.3f}" data-track-index="{20 + k}"></video></div>'
                             + ('<div class="plate" id="plate0"><b>乐欣</b><span>主讲 · 外贸业务讲师</span><em>AI 数字人</em></div>' if k == 0 else "") + "</div>")
            show(f"#{bid}", max(0.3, s["a"] - 0.1) if s["a"] < 1 else s["a"] + 0.9, s["b"] - 0.5, .6, .3)
            J(f'tl.fromTo("#{bid} .bust", {{ x: 60 }}, {{ x: 0, duration: 1.1, ease: "power3.out", immediateRender: false }}, {max(0.3, s["a"] - 0.1) if s["a"] < 1 else s["a"] + 0.9:.3f});')
        else:
            face_vids.append(f'<video id="face{k}" class="clip" src="{src}" muted playsinline data-start="{vs:.3f}" data-duration="{dur + LEAD:.3f}" data-media-start="{ms:.3f}" data-track-index="{40 + k}"></video>')
    if any(s["kind"] == "bust" for s in segs[:1]):
        up("#plate0", 1.6, .5, 20)
    # 圆章：把相邻的圆章段合成显示窗口
    wins = []
    for s in segs:
        if s["kind"] != "face":
            continue
        if wins and s["a"] - wins[-1][1] < 0.3:
            wins[-1][1] = s["b"]
        else:
            wins.append([s["a"], s["b"]])
    brand_name, course_title, teacher_name = _course_meta()
    html.append(f'<div class="layer" id="medl" data-layout-allow-overlap data-layout-allow-occlusion><div id="med"><div class="disc"></div>{"".join(face_vids)}<div class="ring"></div>'
                f'<p class="tag" id="medtag">{esc(teacher_name)}<em>AI 数字人</em></p></div></div>')
    J('tl.set("#medl", { autoAlpha: 0 }, 0);')
    for a_, b_ in wins:
        J(f'tl.fromTo("#medl", {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: .45, ease: "power2.out", immediateRender: false }}, {a_ + .05:.3f}); tl.to("#medl", {{ autoAlpha: 0, duration: .35 }}, {b_ - .3:.3f});')
        J(f'tl.fromTo("#med", {{ scale: .6 }}, {{ scale: 1, duration: .55, ease: "back.out(1.6)", immediateRender: false }}, {a_ + .05:.3f});')
    if wins:
        J(f'tl.set("#medtag", {{ opacity: 0 }}, 0); tl.fromTo("#medtag", {{ opacity: 0 }}, {{ opacity: 1, duration: .4, immediateRender: false }}, {wins[0][0] + .8:.3f}); tl.to("#medtag", {{ opacity: 0, duration: .4 }}, {wins[0][0] + 5.5:.3f});')

    # ---------- 顶部状态栏 ----------
    ms_js = json.dumps([[m["start"], f"{k + 1:02d} {m['title']}"] for k, m in enumerate(mods)], ensure_ascii=False)
    hud = (f'<div class="layer" id="hudl"><div id="hud"><div class="b"><b>{esc(brand_name)}</b><i></i><span>{esc(course_title)} · 第 {lesson} 课 {esc(tl["title"].split("：")[0])}</span></div>'
           f'<div class="m"><span id="hud-m">01 {esc(mods[0]["title"])}</span><div class="bars">' + "".join(f'<i id="hb{k}"></i>' for k in range(len(mods))) + '</div></div></div></div>')
    J(f'(() => {{ const M = {ms_js}; const hm = document.getElementById("hud-m"); tl.to({{}}, {{ duration: {D}, ease: "none", onUpdate() {{ const t = this.time(); let k = 0; M.forEach((m, i) => {{ if (t >= m[0]) k = i; }}); '
      f'if (hm.textContent !== M[k][1]) hm.textContent = M[k][1]; for (let i = 0; i < M.length; i++) document.getElementById("hb" + i).classList.toggle("on", i <= k); }} }}, 0); }})();')
    show("#hudl", 0.4, None, .6)

    pre = "\n".join(f'  tl.set("{s}", {{ opacity: 0 }}, 0);' for s in dict.fromkeys(hide0))
    doc = f"""<!doctype html>
<html lang="zh">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1920, height=1080" />
<script src="assets/vendor/gsap.min.js"></script>
<style>{CSS}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D}" data-width="1920" data-height="1080">
  <div class="layer" id="bgl"><div id="glow"></div><img id="ghost" src="assets/ghost.png" alt=""></div>
  {chr(10).join(html)}
  {chr(10).join(bust_html)}
  {hud}
  <div class="layer" id="fx"><div id="grain"></div><div id="vig"></div></div>
  <audio id="mix" src="assets/audio/mix.wav" data-start="0" data-duration="{D}" data-track-index="1" data-volume="1"></audio>
</div>
<script>
(function () {{
  const tl = gsap.timeline({{ paused: true }});
  const grain = document.getElementById("grain");
  tl.fromTo("#glow", {{ scale: 0.9, opacity: .8 }}, {{ scale: 1.08, opacity: 1, duration: 9, ease: "sine.inOut", yoyo: true, repeat: Math.max(0, Math.floor({D} / 9) - 1) }}, 0);
  tl.fromTo("#ghost", {{ x: 120 }}, {{ x: -260, duration: {D}, ease: "none" }}, 0);
  tl.to({{}}, {{ duration: {D}, ease: "none", onUpdate() {{ const k = Math.floor(this.time() * 12) % 6; grain.style.transform = `translate(${{(k * 13) % 40 - 20}}px, ${{(k * 7) % 40 - 20}}px)`; }} }}, 0);
{pre}
  {chr(10).join("  " + x for x in js)}
  window.__timelines["main"] = tl;
}})();
</script>
</body>
</html>
"""
    (out / "index.html").write_text(doc, encoding="utf-8")
    (out / "meta.json").write_text(json.dumps({"id": f"u{uid}-anim", "name": f"第{lesson}课动画版"}, ensure_ascii=False, indent=2), encoding="utf-8")
    subset_fonts(out)
    return out


if __name__ == "__main__":
    uid = sys.argv[1]
    print("已生成", build(uid, clips="--clips" in sys.argv))
