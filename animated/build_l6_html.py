# -*- coding: utf-8 -*-
"""生成第 6 课全动画版合成 l6-full/index.html。

做法：从已确认的样片 l2-incoterms/index.html 里原样取出“航线长卷”（EXW / FOB / CIF / 点题）的画面与动画，
放进一条子时间轴、整体后移 O = 18.04 秒（样片 EXW 从 3.20 秒开始，课里从 21.24 秒开始）；
再拼上本课其余场景：开场讲师半身、术语定义、报价写法、两处随堂练习定格、对话只听 / 回顾、行动清单。
严格按 units/2/prod/timeline.json 的时间（总长 185.112 秒），互动题暂停点、播放器字幕都不受影响；不烧录字幕。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = (HERE / "l2-incoterms" / "index.html").read_text(encoding="utf-8")
ROOT = HERE.parent
TL = json.loads((ROOT / "units" / "2" / "prod" / "timeline.json").read_text(encoding="utf-8"))
Q = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
O = 18.04
DUR = TL["duration"]

# ---------------- 从样片里取：样式、长卷 DOM、长卷脚本 ----------------
css = re.search(r"<style>(.*?)</style>", SAMPLE, re.S).group(1)
stage = re.search(r'(  <div class="layer" id="stage">.*?\n  </div>\n)', SAMPLE, re.S).group(1)
spot = '  <div class="layer" id="spot"></div>\n'
ui = re.search(r'(  <div class="layer" id="ui">.*?\n  </div>\n)\n', SAMPLE, re.S).group(1)
ui = ui.replace('id="ui"', 'id="wui"').replace('<div id="hud-l"><b>书舟AI</b><i></i><span>外贸新人入门 · 第 6 课 报价与贸易术语</span></div>\n', '')
insight = re.search(r'(  <div class="layer" id="insight".*?\n  </div>\n)\n', SAMPLE, re.S).group(1)
js = re.search(r"<script>\n\(function \(\) \{\n(.*?)\n  window\.__timelines\[\"main\"\] = tl;", SAMPLE, re.S).group(1)
art_js, tl_js = js.split("  // 胶粒：同一张噪点图按时间分步位移（确定性）\n", 1)
tl_js = tl_js.replace("  const tl = gsap.timeline({ paused: true });\n", "").replace("  const $ = s => document.querySelector(s);\n", "")
# 去掉样片自己的开场标题、环境（光晕 / 幽灵字 / 胶粒）、收尾、字幕：这些由本课自己的场景负责
cut = []
for line in tl_js.split("\n"):
    s = line.strip()
    if (s.startswith('tl.fromTo("#title') or s.startswith('document.querySelectorAll("#title') or s.startswith('tl.fromTo("#glow"')
            or s.startswith('tl.fromTo("#ghost"') or s.startswith("const grain") or "grain.style" in s):
        continue
    cut.append(line)
tl_js = "\n".join(cut)
tl_js = tl_js.split("  // ---------- 收尾 ----------")[0]
tl_js = tl_js.replace('"#ui"', '"#wui"').replace("tl.", "wt.")
tl_js = tl_js.replace('wt.fromTo("#wui", { autoAlpha: 0 }, { autoAlpha: 1, duration: .8 }, 3.0);',
                      'wt.set("#wui", { autoAlpha: 0 }, 0); wt.fromTo("#wui", { autoAlpha: 0 }, { autoAlpha: 1, duration: .8, immediateRender: false }, 3.0);')
tl_js = tl_js.replace('wt.fromTo("#stage", { autoAlpha: 0 }, { autoAlpha: 1, duration: .9, ease: "power2.out" }, 2.75);',
                      'wt.set("#stage", { autoAlpha: 0 }, 0); wt.fromTo("#stage", { autoAlpha: 0 }, { autoAlpha: 1, duration: .9, ease: "power2.out", immediateRender: false }, 2.75);')

# ---------------- 本课新增场景 ----------------
q1, q3 = Q["2-q1"]["stem"]["zh"], Q["2-q3"]["stem"]["zh"]
CH = [c for c in TL["cues"] if c["kind"] == "CH"]
listen, review = CH[:6], CH[6:]
recap = TL["recap"]
WHO = {"carter": ("卡特先生", "汉堡采购商", "assets/img/CAST-carter.jpg"), "lin": ("小林", "上海外贸业务员", "assets/img/CAST-lin.jpg")}

def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

notes = "".join(
    f'<div class="note" id="nt{k}"><img src="{WHO[c["who"]][2]}" alt=""><div><p class="en">{esc(c["en"][0])}</p><p class="zh">{esc(c["zh"][0])}</p></div></div>'
    for k, c in enumerate(review))
recap_rows = "".join(f'<li id="rc{k}"><b>{esc(z.split("：")[0])}</b><span>{esc(z.split("：", 1)[1])}</span></li>' for k, (z, e) in enumerate(recap))

new_css = """
/* ---------- 第 6 课新增 ---------- */
#hud { position:absolute; left:72px; right:72px; top:44px; display:flex; justify-content:space-between; align-items:center; }
#hud .b { display:flex; align-items:baseline; gap:18px; }
#hud .b b { font:700 32px "BrandSerif"; letter-spacing:.06em; }
#hud .b i { display:block; width:28px; height:2px; background:var(--brass); align-self:center; }
#hud .b span { font:400 24px "BrandSans"; color:var(--mute); }
#hud .m { display:flex; align-items:center; gap:18px; font:700 26px "BrandSerif"; }
#hud .m .bars { display:flex; gap:8px; } #hud .m .bars i { display:block; width:44px; height:4px; background:rgba(241,235,221,.2); }
#hud .m .bars i.on { background:var(--brass); }
#wui #hud-r { top:40px; left:720px; right:auto; } #wui #legend { top:100px; left:720px; right:auto; }
.scene { position:absolute; inset:0; }
.kick { font:700 26px "BrandSans"; color:var(--brass); letter-spacing:.12em; }
.big-serif { font:700 96px/1.2 "BrandSerif"; }
/* 开场 */
#s1 .txt { position:absolute; left:150px; top:150px; width:900px; }
#s1 h1 { margin-top:20px; }
#s1 .sub { font:700 54px "Inter"; color:var(--brass); margin-top:18px; letter-spacing:.04em; }
#s1 .tags { display:flex; gap:22px; margin-top:56px; }
.ptag { display:flex; align-items:baseline; gap:14px; padding:16px 26px; border:2px solid rgba(241,235,221,.35); font:700 40px "Inter"; }
.ptag small { font:400 26px "BrandSans"; color:var(--mute); }
.ptag em { font-style:normal; color:var(--brass); }
#why { position:absolute; left:150px; top:600px; font:700 60px "BrandSerif"; color:var(--brass); }
/* 讲师：半身 / 圆章 */
.half { position:absolute; right:150px; top:190px; width:676px; height:640px; border-radius:338px 338px 0 0; overflow:hidden;
  background:radial-gradient(circle at 50% 40%, #31443B, #1E2B25 72%); box-shadow:inset 0 0 0 3px rgba(210,171,99,.55); }
.half video { position:absolute; left:0; bottom:0; width:676px; height:585px;
  -webkit-mask-image:linear-gradient(to bottom, #000 62%, transparent 96%); mask-image:linear-gradient(to bottom, #000 62%, transparent 96%); }
.half::after { content:""; position:absolute; left:0; right:0; bottom:0; height:6px; background:var(--brass); }
.half-glow { position:absolute; right:10px; top:40px; width:960px; height:960px; border-radius:50%; background:radial-gradient(circle, rgba(210,171,99,.30), rgba(210,171,99,0) 62%); }
.plate { position:absolute; right:860px; top:700px; padding-left:16px; border-left:3px solid var(--brass); }
.plate b { display:block; font:700 34px "BrandSerif"; } .plate span { display:block; font:400 24px "BrandSans"; color:var(--mute); margin-top:4px; }
.plate em { display:inline-block; margin-top:8px; font:700 20px "BrandSans"; font-style:normal; color:var(--bg); background:#D9D3C4; padding:2px 10px; }
#med { position:absolute; left:1660px; top:112px; width:188px; height:188px; }
#med .disc { position:absolute; inset:0; border-radius:50%; background:radial-gradient(circle at 50% 35%, #31443B, #1E2B25 75%); box-shadow:0 18px 40px rgba(0,0,0,.45); }
#med video { position:absolute; inset:5px; width:178px; height:178px; border-radius:50%; object-fit:cover; }
#med .ring { position:absolute; inset:0; border-radius:50%; border:4px solid var(--brass); }
#med .tag { position:absolute; left:50%; top:196px; width:260px; margin-left:-130px; text-align:center; font:700 22px "BrandSans"; color:var(--ink); }
#med .tag em { font-style:normal; color:var(--brass); margin-left:8px; font-weight:400; }
/* 章节分隔 */
.div { position:absolute; inset:0; background:var(--bg); }
.div .no { position:absolute; left:150px; top:330px; font:700 260px/1 "Inter"; color:var(--brass); }
.div .t { position:absolute; left:640px; top:380px; }
.div .t b { display:block; font:700 104px "BrandSerif"; } .div .t span { display:block; font:400 40px "Inter"; color:var(--mute); margin-top:12px; letter-spacing:.06em; }
.div .ln { position:absolute; left:640px; top:640px; width:900px; height:3px; background:var(--brass); transform-origin:0 50%; }
/* 术语定义 */
#s2 .h { position:absolute; left:150px; top:200px; }
#s2 .h p { font:700 30px "BrandSans"; color:var(--brass); letter-spacing:.1em; }
#s2 .h h2 { font:700 84px "BrandSerif"; margin-top:14px; }
.row2 { position:absolute; left:150px; width:1300px; height:150px; display:flex; align-items:center; gap:40px; border-top:2px solid rgba(241,235,221,.15); }
.row2 .ic { width:110px; height:110px; flex:none; display:grid; place-items:center; }
.row2 b { font:700 64px "BrandSerif"; }
.row2 .ln2 { flex:1; height:6px; background:rgba(241,235,221,.15); position:relative; }
.row2 .ln2 i { position:absolute; left:0; top:0; height:100%; width:100%; background:var(--brass); transform-origin:0 50%; }
#stampx { position:absolute; left:1250px; top:190px; width:330px; height:330px; border-radius:50%; border:5px solid var(--brass); display:grid; place-items:center; text-align:center; color:var(--brass); }
#stampx b { display:block; font:700 64px "Inter"; } #stampx span { display:block; font:700 28px "BrandSerif"; margin-top:6px; } #stampx small { display:block; font:400 22px "Inter"; margin-top:4px; }
/* 报价写法 */
#s4 .h { position:absolute; left:150px; top:180px; }
#s4 .h h2 { font:700 76px "BrandSerif"; margin-top:12px; }
#s4 .h h2 em { font-style:normal; color:var(--brass); }
#s4 .bad { position:absolute; left:150px; top:420px; font:700 44px "Inter"; color:rgba(241,235,221,.55); }
#s4 .bad s { text-decoration-thickness:4px; text-decoration-color:#C96A4F; }
#s4 .bad small { font:400 28px "BrandSans"; color:var(--mute); margin-left:24px; }
.ticket { position:absolute; top:540px; width:720px; height:230px; background:#F1EBDD; color:#1B1F1D; display:flex; }
.ticket .l { width:200px; background:var(--brass); display:grid; place-items:center; font:700 54px "Inter"; color:#1B1F1D; }
.ticket .r { flex:1; padding:30px 34px; }
.ticket .r small { display:block; font:700 24px "BrandSans"; color:#6C736E; letter-spacing:.08em; }
.ticket .r b { display:block; font:700 64px "Inter"; margin-top:8px; }
.ticket .r em { display:inline-block; margin-top:8px; font:700 40px "BrandSerif"; font-style:normal; padding:0 10px; background:linear-gradient(#F1EBDD 55%, rgba(210,171,99,.65) 55%); }
/* 随堂练习定格 */
.ck { position:absolute; left:220px; top:170px; width:1360px; padding:50px 60px; background:#22322B; border-top:4px solid var(--brass); }
.ck p.k2 { font:700 28px "BrandSans"; color:var(--brass); letter-spacing:.1em; }
.ck h3 { font:700 60px/1.4 "BrandSerif"; margin-top:18px; }
.ck .hint { font:400 28px "BrandSans"; color:var(--mute); margin-top:22px; }
/* 实战对话 */
#s6bg { position:absolute; inset:-40px; }
#s6bg img { width:100%; height:100%; object-fit:cover; filter:blur(3px) brightness(.38) saturate(.8); }
#s6 .h { position:absolute; left:150px; top:200px; width:1000px; }
#s6 .h h2 { font:700 72px/1.3 "BrandSerif"; margin-top:14px; }
#s6 .qx { position:absolute; left:150px; top:560px; padding:22px 30px; border-left:5px solid var(--brass); background:rgba(22,33,28,.8); font:700 52px "BrandSerif"; }
#s6 .qx small { display:block; font:700 26px "BrandSans"; color:var(--brass); letter-spacing:.1em; margin-bottom:8px; }
.who { position:absolute; top:300px; width:420px; text-align:center; }
.who .pf { position:relative; width:300px; height:300px; margin:0 auto; }
.who .pf img { width:300px; height:300px; border-radius:50%; object-fit:cover; display:block; border:5px solid rgba(241,235,221,.4); }
.who .pf .on { position:absolute; inset:-14px; border-radius:50%; border:6px solid var(--brass); }
.who b { display:block; font:700 46px "BrandSerif"; margin-top:26px; } .who span { display:block; font:400 28px "BrandSans"; color:var(--mute); margin-top:6px; }
.who .wave { display:flex; justify-content:center; gap:8px; height:60px; margin-top:20px; align-items:center; }
.who .wave i { display:block; width:10px; height:60px; background:var(--brass); transform-origin:50% 50%; }
#lsn { position:absolute; left:150px; top:170px; display:flex; gap:20px; align-items:center; }
#lsn b { padding:10px 22px; background:var(--brass); color:#1B1F1D; font:700 30px "BrandSans"; } #lsn span { font:700 30px "Inter"; color:var(--mute); }
#notes { position:absolute; left:150px; top:230px; width:1300px; height:620px; overflow:hidden; }
#notes .in { position:absolute; left:0; right:0; top:0; }
.note { display:flex; gap:26px; align-items:flex-start; padding:16px 0; border-bottom:1px solid rgba(241,235,221,.12); }
.note img { width:74px; height:74px; border-radius:50%; object-fit:cover; flex:none; }
.note .en { font:600 34px/1.35 "Inter"; } .note .zh { font:400 26px "BrandSans"; color:var(--mute); margin-top:4px; }
.note.cur .en { color:var(--brass); }
/* 行动清单 */
#s10 .txt { position:absolute; left:150px; top:200px; width:1000px; }
#s10 h2 { font:700 72px/1.35 "BrandSerif"; margin-top:16px; }
#s10 h2 em { font-style:normal; color:var(--brass); } #s10 h2 span { display:block; }
#s10 ul { list-style:none; margin-top:40px; }
#s10 li { display:flex; gap:24px; align-items:baseline; padding:14px 0; border-bottom:1px solid rgba(241,235,221,.15); }
#s10 li::before { content:"✓"; color:var(--brass); font:700 34px "Inter"; }
#s10 li b { font:700 38px "Inter"; width:120px; } #s10 li span { font:400 30px "BrandSans"; color:#D9D5CB; }
#nextbar { position:absolute; left:150px; top:730px; width:900px; padding:20px 28px; background:#F1EBDD; color:#1B1F1D; display:flex; justify-content:space-between; align-items:baseline; }
#nextbar b { font:700 34px "BrandSerif"; } #nextbar span { font:700 24px "Inter"; color:#6C736E; letter-spacing:.1em; }
"""

new_dom = f"""
  <div class="layer" id="s1">
    <div class="half-glow" id="hglow"></div>
    <div class="txt"><p class="kick" id="s1k">第 6 课 · 01 业务场景 THE CASE</p><h1 class="big-serif" id="s1t">报价与贸易术语</h1><p class="sub" id="s1s">EXW · FOB · CIF</p>
      <div class="tags"><div class="ptag" id="pt0"><small>同一批钢材</small>EXW 价 <em>?</em></div><div class="ptag" id="pt1">FOB 价 <em>?</em></div><div class="ptag" id="pt2">CIF 价 <em>?</em></div></div></div>
    <p id="why">为什么不一样？</p>
  </div>
  <div class="layer" id="halfA" data-layout-allow-overlap data-layout-allow-occlusion>
    <div class="half"><video id="vhA" class="clip" src="assets/clips/bust_a.webm" muted playsinline data-start="0.52" data-duration="9.6" data-media-start="0" data-track-index="20"></video></div>
    <div class="plate" id="plA"><b>思妍</b><span>主讲 · 外贸业务讲师</span><em>AI 数字人</em></div>
  </div>
  <div class="layer" id="d2"><div class="div"><p class="no">02</p><div class="t"><b>核心知识</b><span>KEY CONCEPTS</span></div><i class="ln"></i></div></div>
  <div class="layer" id="s2">
    <div class="h"><p id="s2k">贸易术语 · INCOTERMS</p><h2 id="s2h">买卖双方的一份约定</h2></div>
    <div class="row2" id="r1" style="top:470px"><div class="ic"><svg width="96" height="96" viewBox="0 0 96 96"><circle cx="48" cy="48" r="40" fill="none" stroke="#D2AB63" stroke-width="6"/><text x="48" y="64" text-anchor="middle" font-family="Inter" font-weight="700" font-size="44" fill="#D2AB63">$</text></svg></div><b>谁付哪一段运费</b><div class="ln2"><i></i></div></div>
    <div class="row2" id="r2" style="top:640px"><div class="ic"><svg width="96" height="96" viewBox="0 0 96 96"><rect x="24" y="24" width="48" height="48" transform="rotate(45 48 48)" fill="#7DB59A"/></svg></div><b>风险在哪里交接</b><div class="ln2"><i style="background:#7DB59A"></i></div></div>
    <div id="stampx"><div><b>2020</b><span>国际商会</span><small>ICC · Incoterms®</small></div></div>
  </div>
{stage}{spot}{ui}{insight}
  <div class="layer" id="s4">
    <div class="h"><p class="kick" id="s4k">报价的写法</p><h2 id="s4h">价格 + <em>术语</em> + <em>地点</em>，写在一起</h2></div>
    <p class="bad" id="s4bad"><s>USD 680 / ton</s><small>只写价格：客户不知道是哪一种价</small></p>
    <div class="ticket" id="tk1" style="left:150px"><div class="l">FOB</div><div class="r"><small>报价一</small><b>USD 680 / 吨</b><em id="tk1e">FOB 上海</em></div></div>
    <div class="ticket" id="tk2" style="left:1000px"><div class="l">CIF</div><div class="r"><small>报价二</small><b>USD 720 / 吨</b><em id="tk2e">CIF 汉堡</em></div></div>
  </div>
  <div class="layer" id="q1"><div class="ck"><p class="k2">随堂练习 1 / 2</p><h3>{esc(q1)}</h3><p class="hint">视频已暂停，在下方作答</p></div></div>
  <div class="layer" id="d3"><div class="div"><p class="no">03</p><div class="t"><b>实战对话</b><span>ROLEPLAY</span></div><i class="ln"></i></div></div>
  <div class="layer" id="s6">
    <div id="s6bg"><img src="assets/img/IMG-2-b.jpg" alt=""></div>
    <div class="h" id="s6h"><p class="kick">实战对话 · 钢卷报价</p><h2>卡特先生要采购 500 吨钢卷，小林正在报价</h2></div>
    <div class="qx" id="s6q"><small>注意听</small>CIF 汉堡的价格是多少？</div>
    <div id="lsn"><b>只听 · Listen only</b><span id="lsn-n">1 / 6</span></div>
    <div class="who" id="wc" style="left:430px"><div class="pf"><img src="{WHO['carter'][2]}" alt=""><i class="on" id="wc-on"></i></div><b>{WHO['carter'][0]}</b><span>{WHO['carter'][1]}</span><div class="wave" id="wc-w"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div></div>
    <div class="who" id="wl" style="left:1070px"><div class="pf"><img src="{WHO['lin'][2]}" alt=""><i class="on" id="wl-on"></i></div><b>{WHO['lin'][0]}</b><span>{WHO['lin'][1]}</span><div class="wave" id="wl-w"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div></div>
  </div>
  <div class="layer" id="q2"><div class="ck"><p class="k2">随堂练习 2 / 2</p><h3>{esc(q3)}</h3><p class="hint">视频已暂停，在下方作答</p></div></div>
  <div class="layer" id="s9">
    <div id="s9h" style="position:absolute;left:150px;top:150px"><p class="kick">再看一遍对话 · 通话记录</p></div>
    <div id="notes"><div class="in" id="notes-in">{notes}</div></div>
  </div>
  <div class="layer" id="d4"><div class="div"><p class="no">04</p><div class="t"><b>行动清单</b><span>ACTION CHECKLIST</span></div><i class="ln"></i></div></div>
  <div class="layer" id="s10">
    <div class="half-glow"></div>
    <div class="txt"><p class="kick" id="s10k">记住一句话</p><h2 id="s10h"><span>运费付到哪里，</span><span><em>不等于</em>风险转到哪里。</span></h2><ul>{recap_rows}</ul></div>
    <div id="nextbar"><b>下一课：付款方式与收款风险</b><span>NEXT · L07</span></div>
  </div>
  <div class="layer" id="halfC" data-layout-allow-overlap data-layout-allow-occlusion>
    <div class="half"><video id="vhC" class="clip" src="assets/clips/bust_c.webm" muted playsinline data-start="174.262" data-duration="9.12" data-media-start="0" data-track-index="21"></video></div>
  </div>
  <div class="layer" id="medl" data-layout-allow-overlap data-layout-allow-occlusion>
    <div id="med"><div class="disc"></div>
      <video id="vmA" class="clip" src="assets/clips/face_a.webm" muted playsinline data-start="9.3" data-duration="98.18" data-media-start="8.78" data-track-index="22"></video>
      <video id="vmB" class="clip" src="assets/clips/face_b.webm" muted playsinline data-start="138.014" data-duration="6.24" data-media-start="0" data-track-index="23"></video>
      <div class="ring"></div><p class="tag" id="medtag">思妍<em>AI 数字人</em></p></div>
  </div>
  <div class="layer" id="hudl"><div id="hud"><div class="b"><b>若木书舟</b><i></i><span>外贸新人入门 · 第 6 课 报价与贸易术语</span></div>
    <div class="m"><span id="hud-m">01 业务场景</span><div class="bars"><i id="hb0"></i><i id="hb1"></i><i id="hb2"></i><i id="hb3"></i></div></div></div></div>
"""

# 讲话窗口（对话只听段）：谁在说、什么时候说
talk = [[c["who"], round(c["start"], 3), round(c["start"] + c["speech"], 3)] for c in listen]
rev = [[round(c["start"], 3), round(c["start"] + c["speech"], 3)] for c in review]

new_js = f"""
  // ================= 第 6 课：全局 =================
  const DUR = {DUR};
  tl.fromTo("#glow", {{ scale: 0.9, opacity: .8 }}, {{ scale: 1.08, opacity: 1, duration: 9, ease: "sine.inOut", yoyo: true, repeat: Math.max(0, Math.floor(DUR / 9) - 1) }}, 0);
  tl.fromTo("#ghost", {{ x: 120 }}, {{ x: -260, duration: DUR, ease: "none" }}, 0);
  const grain = $("#grain");
  tl.to({{}}, {{ duration: DUR, ease: "none", onUpdate() {{ const k = Math.floor(this.time() * 12) % 6; grain.style.transform = `translate(${{(k * 13) % 40 - 20}}px, ${{(k * 7) % 40 - 20}}px)`; }} }}, 0);
  // 顶部：品牌 + 当前环节 + 4 段进度
  const MODS = [[0, "01 业务场景"], [9.41, "02 核心知识"], [99.52, "03 实战对话"], [174.342, "04 行动清单"]];
  const hm = $("#hud-m");
  tl.to({{}}, {{ duration: DUR, ease: "none", onUpdate() {{
    const t = this.time(); let k = 0; MODS.forEach((m, i) => {{ if (t >= m[0]) k = i; }});
    if (hm.textContent !== MODS[k][1]) hm.textContent = MODS[k][1];
    for (let i = 0; i < 4; i++) document.getElementById("hb" + i).classList.toggle("on", i <= k);
  }} }}, 0);
  const layers = ["#stage", "#wui", "#spot", "#hudl", "#s1", "#halfA", "#d2", "#s2", "#s4", "#q1", "#d3", "#s6", "#q2", "#s9", "#d4", "#s10", "#halfC", "#medl", "#insight"];
  layers.forEach(s => tl.set(s, {{ autoAlpha: 0 }}, 0));
  const show = (s, a, b, fi = .5, fo = .4) => {{
    tl.fromTo(s, {{ autoAlpha: 0 }}, {{ autoAlpha: 1, duration: fi, ease: "power2.out", immediateRender: false }}, a);
    if (b != null) tl.to(s, {{ autoAlpha: 0, duration: fo, ease: "power1.in" }}, b);
  }};
  const hide0 = s => tl.set(s, {{ opacity: 0 }}, 0);
  ["#pt0", "#pt1", "#pt2", "#why", "#plA", "#r1", "#r2", "#stampx", "#s4bad", "#tk1", "#tk2", "#s6h", "#s6q", "#s10k", "#s10h", "#rc0", "#rc1", "#rc2", "#nextbar",
   "#s1k", "#s1t", "#s1s", "#s2k", "#s2h", "#s4k", "#s4h", "#s9h"].forEach(hide0);
  const up = (s, t, d = .6, y = 40) => tl.fromTo(s, {{ opacity: 0, y }}, {{ opacity: 1, y: 0, duration: d, ease: "power3.out", immediateRender: false }}, t);
  const divider = (s, a, b) => {{
    show(s, a, b, .25, .3);
    tl.fromTo(s + " .no", {{ x: -80, opacity: 0 }}, {{ x: 0, opacity: 1, duration: .5, ease: "power3.out", immediateRender: false }}, a);
    tl.fromTo(s + " .t", {{ x: 60, opacity: 0 }}, {{ x: 0, opacity: 1, duration: .5, ease: "power3.out", immediateRender: false }}, a + .12);
    tl.fromTo(s + " .ln", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .7, ease: "power3.inOut", immediateRender: false }}, a + .1);
  }};

  // ================= 01 业务场景（0.6–9.41）：讲师半身 + 课题 =================
  show("#s1", 0.2, 8.95, .6, .3);
  show("#halfA", 0.45, 8.55, .6, .35);
  tl.fromTo("#halfA .half", {{ x: 60 }}, {{ x: 0, duration: 1.2, ease: "power3.out", immediateRender: false }}, 0.45);
  tl.fromTo("#hglow", {{ scale: .85, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 1.4, ease: "power2.out", immediateRender: false }}, 0.3);
  up("#s1k", 0.5); up("#s1t", 0.75, .8, 60); up("#s1s", 1.15);
  up("#plA", 1.6, .5, 20);
  [["#pt0", 2.24], ["#pt1", 5.28], ["#pt2", 5.6]].forEach(([s, t]) => tl.fromTo(s, {{ opacity: 0, scale: .8 }}, {{ opacity: 1, scale: 1, duration: .45, ease: "back.out(2)", immediateRender: false }}, t));
  tl.fromTo("#why", {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: .6, ease: "power3.out", immediateRender: false }}, 7.5);
  show("#hudl", 0.4, null, .6);

  // 讲师从半身缩成右下角圆章（同一段原片，口型连续）
  show("#medl", 9.45, 107.7, .5, .4);
  tl.fromTo("#med", {{ scale: .6 }}, {{ scale: 1, duration: .6, ease: "back.out(1.6)", immediateRender: false }}, 9.45);
  tl.set("#medtag", {{ opacity: 0 }}, 0);
  tl.fromTo("#medtag", {{ opacity: 0 }}, {{ opacity: 1, duration: .4, immediateRender: false }}, 10.2);
  tl.to("#medtag", {{ opacity: 0, duration: .4 }}, 15.0);

  // ================= 02 核心知识 · 术语定义（9.41–21.24） =================
  divider("#d2", 9.41, 10.1);
  show("#s2", 10.45, 20.3, .4, .4);
  up("#s2k", 10.5); up("#s2h", 10.7, .7, 50);
  up("#r1", 12.2, .5, 30); tl.fromTo("#r1 .ln2 i", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 1.3, ease: "power2.inOut", immediateRender: false }}, 12.6);
  up("#r2", 14.0, .5, 30); tl.fromTo("#r2 .ln2 i", {{ scaleX: 0 }}, {{ scaleX: .55, duration: 1.0, ease: "power2.inOut", immediateRender: false }}, 14.4);
  tl.fromTo("#stampx", {{ opacity: 0, scale: 1.8, rotation: -14 }}, {{ opacity: 1, scale: 1, rotation: -8, duration: .35, ease: "power4.in", immediateRender: false }}, 17.55);

  // ================= 02 核心知识 · 航线长卷（样片，整体后移 {O} 秒） =================
  const wt = gsap.timeline();
{tl_js}
  tl.add(wt, {O});
  tl.set("#insight", {{ autoAlpha: 0 }}, 83.4);

  // ================= 报价写法（83.16–95.39） =================
  show("#s4", 83.45, 94.95, .5, .3);
  up("#s4k", 83.2); up("#s4h", 83.4, .7, 50);
  tl.fromTo("#s4bad", {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: .5, immediateRender: false }}, 85.4);
  tl.fromTo("#tk1", {{ opacity: 0, y: 60, rotation: -3 }}, {{ opacity: 1, y: 0, rotation: -1.5, duration: .7, ease: "back.out(1.4)", immediateRender: false }}, 86.6);
  tl.fromTo("#tk1e", {{ backgroundSize: "0% 100%" }}, {{ backgroundSize: "100% 100%", duration: .5, immediateRender: false }}, 88.7);
  tl.fromTo("#tk2", {{ opacity: 0, y: 60, rotation: 3 }}, {{ opacity: 1, y: 0, rotation: 1.5, duration: .7, ease: "back.out(1.4)", immediateRender: false }}, 90.9);
  tl.fromTo("#tk2e", {{ backgroundSize: "0% 100%" }}, {{ backgroundSize: "100% 100%", duration: .5, immediateRender: false }}, 93.6);

  // ================= 随堂练习 1（95.39–99.52，定格 98.32） =================
  show("#q1", 95.35, 99.15, .45, .3);
  tl.fromTo("#q1 .ck", {{ y: 50 }}, {{ y: 0, duration: .55, ease: "power3.out", immediateRender: false }}, 95.35);

  // ================= 03 实战对话：引入（99.52–108.56） =================
  divider("#d3", 99.52, 100.1);
  show("#s6", 100.45, null, .4);
  tl.fromTo("#s6bg", {{ scale: 1.08 }}, {{ scale: 1.0, duration: 37, ease: "none", immediateRender: false }}, 100.45);
  up("#s6h", 100.6, .7, 40);
  tl.fromTo("#s6q", {{ opacity: 0, x: -40 }}, {{ opacity: 1, x: 0, duration: .6, ease: "power3.out", immediateRender: false }}, 103.95);
  tl.to(["#s6h", "#s6q"], {{ opacity: 0, duration: .5 }}, 108.0);

  // 只听（108.56–138.09）：两人头像，谁在说谁亮，声波跳动；不出现任何台词文字（第 2 题考的就是价格）
  ["#lsn", "#wc", "#wl"].forEach(s => tl.set(s, {{ opacity: 0 }}, 0));
  tl.fromTo("#lsn", {{ opacity: 0 }}, {{ opacity: 1, duration: .4, immediateRender: false }}, 108.3);
  tl.fromTo("#wc", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: .6, ease: "power3.out", immediateRender: false }}, 108.2);
  tl.fromTo("#wl", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: .6, ease: "power3.out", immediateRender: false }}, 108.35);
  const TALK = {json.dumps(talk)};
  const wv = {{ carter: [...document.querySelectorAll("#wc-w i")], lin: [...document.querySelectorAll("#wl-w i")] }};
  const on = {{ carter: $("#wc-on"), lin: $("#wl-on") }}, nn = $("#lsn-n");
  tl.to({{}}, {{ duration: 30, ease: "none", onUpdate() {{
    const t = 108.2 + this.time(); let cur = null, idx = 0;
    TALK.forEach((x, i) => {{ if (t >= x[1] - 0.1 && t <= x[2] + 0.15) {{ cur = x[0]; idx = i; }} else if (t > x[2]) idx = Math.max(idx, i + 1 > 5 ? 5 : i + 1); }});
    for (const k of ["carter", "lin"]) {{
      on[k].style.opacity = cur === k ? 1 : 0;
      wv[k].forEach((b, j) => {{ const a = cur === k ? 0.25 + 0.75 * Math.abs(Math.sin(t * (7 + j * 1.7) + j * 1.3)) : 0.12; b.style.transform = `scaleY(${{a.toFixed(3)}})`; }});
    }}
    const label = `${{Math.min(6, idx + 1)}} / 6`; if (nn.textContent !== label) nn.textContent = label;
  }} }}, 108.2);
  tl.to("#s6", {{ autoAlpha: 0, duration: .3 }}, 137.7);

  // ================= 随堂练习 2（138.09–142.46，定格 141.264）+ 讲师圆章回来 =================
  show("#q2", 138.05, 142.0, .45, .3);
  tl.fromTo("#q2 .ck", {{ y: 50 }}, {{ y: 0, duration: .55, ease: "power3.out", immediateRender: false }}, 138.05);
  show("#medl", 138.0, 144.15, .45, .4);

  // ================= 对话回顾（142.46–174.34）：通话记录逐条出现，当前句点亮 =================
  show("#s9", 142.35, 173.95, .5, .3);
  up("#s9h", 142.4);
  const REV = {json.dumps(rev)};
  REV.forEach(([a, b], k) => {{
    tl.set("#nt" + k, {{ opacity: 0 }}, 0);
    tl.fromTo("#nt" + k, {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: .45, ease: "power3.out", immediateRender: false }}, a - 0.15);
  }});
  const notesEl = [...document.querySelectorAll(".note")];
  tl.to({{}}, {{ duration: 32, ease: "none", onUpdate() {{
    const t = 142.35 + this.time(); let k = -1; REV.forEach((x, i) => {{ if (t >= x[0] - 0.15) k = i; }});
    notesEl.forEach((n, i) => n.classList.toggle("cur", i === k));
  }} }}, 142.35);

  // ================= 04 行动清单（174.34–183.91）：讲师半身回来 =================
  divider("#d4", 174.3, 174.7);
  show("#s10", 175.05, null, .4);
  show("#halfC", 175.0, 183.2, .6, .4);
  tl.fromTo("#halfC .half", {{ x: 60 }}, {{ x: 0, duration: 1.0, ease: "power3.out", immediateRender: false }}, 175.0);
  up("#s10k", 175.1); up("#s10h", 175.35, .8, 50);
  tl.fromTo("#s10h em", {{ color: "#F1EBDD" }}, {{ color: "#D2AB63", duration: .3, immediateRender: false }}, 176.94);
  [0, 1, 2].forEach(k => tl.fromTo("#rc" + k, {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: .45, ease: "power3.out", immediateRender: false }}, 178.0 + k * 0.35));
  tl.fromTo("#nextbar", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: .6, ease: "power3.out", immediateRender: false }}, 179.6);
"""

import os
VARIANTS = {
    # 方案甲：无框融入——去掉拱形画框，讲师半身（头顶到手下方，crop=620:740:650:90）直接站在舞台上，底部渐隐进背景
    "free": """
.half { right:110px; top:120px; width:744px; height:888px; border-radius:0; overflow:visible; background:none; box-shadow:none; }
.half::after { display:none; }
.half video { left:0; bottom:0; width:744px; height:888px;
  -webkit-mask-image:linear-gradient(to bottom, #000 70%, rgba(0,0,0,.55) 85%, transparent 98%); mask-image:linear-gradient(to bottom, #000 70%, rgba(0,0,0,.55) 85%, transparent 98%); }
.half-glow { right:40px; top:100px; width:880px; height:880px; background:radial-gradient(circle, rgba(210,171,99,.34), rgba(210,171,99,0) 60%); }
.plate { right:900px; top:640px; }
.st-a, .st-b { top:620px !important; } #neq { top:610px; }
""",
    # 方案乙：大圆章——与讲解时右上角的小圆章同一语言
    "circle": """
.half { right:190px; top:200px; width:560px; height:560px; border-radius:50%; overflow:hidden;
  background:radial-gradient(circle at 50% 35%, #31443B, #1E2B25 75%); box-shadow:0 30px 70px rgba(0,0,0,.45), inset 0 0 0 4px #D2AB63; }
.half::after { content:""; position:absolute; inset:-28px; border-radius:50%; border:1.5px solid rgba(210,171,99,.45); height:auto; background:none; }
.half video { left:-18px; bottom:-30px; width:596px; height:516px; -webkit-mask-image:none; mask-image:none; }
.half-glow { right:110px; top:120px; width:720px; height:720px; }
.plate { right:790px; top:640px; }
""",
}
_v = VARIANTS.get(os.environ.get("L6_TEACHER", "free"), "")
new_css += _v

html = f"""<!doctype html>
<html lang="zh">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1920, height=1080" />
<script src="assets/vendor/gsap.min.js"></script>
<style>{css}{new_css}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1920" data-height="1080">

  <div class="layer" id="bgl"><div id="glow"></div><img id="ghost" src="assets/ghost.png" alt=""></div>
{new_dom}
  <div class="layer" id="fx"><div id="grain"></div><div id="vig"></div></div>

  <audio id="mix" src="assets/audio/mix.wav" data-start="0" data-duration="{DUR}" data-track-index="1" data-volume="1"></audio>
</div>

<script>
(function () {{
{art_js}
  const tl = gsap.timeline({{ paused: true }});
  const $ = s => document.querySelector(s);
{new_js}
  window.__timelines["main"] = tl;
}})();
</script>
</body>
</html>
"""
(HERE / "l6-full" / "index.html").write_text(html, encoding="utf-8")
print("已生成", HERE / "l6-full" / "index.html", "总长", DUR)
