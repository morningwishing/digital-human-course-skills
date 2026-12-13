"""timeline.json + 题库 + 成片 → player/dist/（离线静态站：双击 index.html 即可）。

用法：python tools/export_player.py
  - 课程数据写成 dist/course.js（window.COURSE = …），不用 fetch，file:// 下也能读；
  - 成片取 units/<课时>/out/<课时>.mp4（finish.py 产物）；没有成片的课时显示“制作中”；
  - 字幕、互动点、章节全部来自 timeline.json，与视频同源，不会错位；
  - 界面文字来自 player/i18n/ui.json，写成 dist/i18n/zh.js、en.js；
  - 字体按页面实际用字裁成 woff2 子集，不引用任何外网资源；
  - 课程首页的大纲来自 data/outline.json（没有时就用已制作的课时），情景图缩成 img/scene-<课号>.jpg。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

SRC = lib.ROOT / "player" / "src"
UI = lib.ROOT / "player" / "i18n" / "ui.json"
DIST = lib.ROOT / "player" / "dist"
FONTS = lib.ROOT / "assets" / "fonts"
TEACHER = lib.ROOT / "assets" / "teacher" / "siyan_half.png"   # 课程首页大封面的讲师半身抠像（2026-10-18 换成第 6 课样例课的思妍）
WECHAT_QR = lib.ROOT / "assets" / "contact" / "wechat_qr.png"  # 页脚“了解课程定制”弹窗里的微信二维码（替换这个文件即可）
MAX_WORDS = 14
LANGS = ("zh", "en", "ja", "ko")
VIDEO_LANGS = ("en", "ja", "ko")     # 分语言成片：units/<课时>/out/<课时>.<语言>.mp4（如第 6 课英文版）
CONTENT = lib.ROOT / "player" / "i18n" / "content.json"   # 课程内容译文：中文原文 → {en, ja, ko}
README = """{brand} · {title} · 离线互动播放器（可播放 {avail} 节课）

一、打开
  双击 index.html 即可，不需要联网，也不需要安装任何软件。
  浏览器：推荐电脑上用 Chrome 或 Edge（近两年的版本）打开。
  注意：index.html、course.js 和 media、img、i18n、fonts 这几个文件夹必须放在同一个目录里，不能单独拷走 index.html。

二、学习
  1. 首页左侧是课程目录，点一节课，右侧显示这节课的预览（场景、学完你能、本课要点），
     点“开始学习”进入播放；顶部的“继续学习”按钮直接回到上次学到的地方。标“制作中”的课还没上线，可以先看预览。
  2. 视频播到“检查点”会自动暂停，题目从视频底部弹出；答对后点“继续播放”。
     对话题可以点“重听对话”再听一遍；不想作答可以点右上角“跳过”（不计分）。
  3. 右侧“章节”可以跳到任意环节；进度条上的菱形是互动题，点它直接去做这道题。
  4. 一节课播完会显示答题结果，可以“重看本课”或进入“下一课”。

三、字幕
  控制条上的“中”“EN”两个按钮分别开关中文行和英文行。
  讲解部分：中文在上、英文在下；英文对话部分：英文原句在上、中文释义在下。
  对话第一遍“只听”时不显示字幕，这是为了先练听力，答完题后的“对话回顾”会显示全文。

四、其他
  倍速：点控制条上的“1×”循环切换 0.75× / 1× / 1.25× / 1.5×。
  界面语言：右上角可切换中文 / English。
  学习进度保存在本机浏览器里；换电脑或清除浏览器数据后进度会重新开始。
  放到网站上：把整个文件夹原样上传到任意静态网站空间即可。
"""


def sync(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or dst.stat().st_size != src.stat().st_size or dst.stat().st_mtime < src.stat().st_mtime:
        shutil.copy2(src, dst)


def split_cap(c: dict) -> list[dict]:
    """英文为主行的字幕（对话）超过 14 个词时，在标点处断成几条，时间按词数分配；中文释义每条都保留。"""
    words = c.get("en", "").split()
    if c.get("lang") != "en" or len(words) <= MAX_WORDS:
        return [c]
    pieces, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[,.;:!?]$", w) and len(cur) >= 4:
            pieces.append(cur)
            cur = []
    if cur:
        pieces.append(cur)
    merged = []                                   # 相邻小段合并，单条不超过上限
    for p in pieces:
        if merged and len(merged[-1]) + len(p) <= MAX_WORDS:
            merged[-1] = merged[-1] + p
        else:
            merged.append(p)
    out = []
    for p in merged:                              # 没有标点可断的长段：按需要的段数均分，不留孤词
        n = -(-len(p) // MAX_WORDS)
        size = -(-len(p) // n)
        out += [p[i:i + size] for i in range(0, len(p), size)]
    total, t, res = len(words), c["t0"], []
    for k, p in enumerate(out):
        t1 = c["t1"] if k == len(out) - 1 else round(t + (c["t1"] - c["t0"]) * len(p) / total, 3)
        res.append({**c, "t0": t, "t1": t1, "en": " ".join(p)})
        t = t1
    return res


def cap_out(c: dict) -> dict:
    return {k: c[k] for k in ("t0", "t1", "zh", "en", "who", "lang", "hidden") if c.get(k) not in (None, "")}


def unit_entry(root: Path, dist: Path, uid: str) -> dict:
    prod = root / "units" / uid / "prod"
    cues = lib.read_json(prod / "cues.json")
    entry = {"id": uid, "lesson": cues["lesson"], "title": cues["title"], "title_en": cues["title_en"],
             "recap": [{"zh": z, "en": e} for z, e in cues.get("recap", [])], "available": False, "duration": 0,
             "anchors": [], "modules": [], "captions": []}
    out = root / "units" / uid / "out"
    mp4, tl_p = out / f"{uid}.mp4", prod / "timeline.json"
    if mp4.exists() and tl_p.exists():
        tl = lib.read_json(tl_p)
        dv = lib.ffprobe_duration(mp4)
        if abs(dv - tl["duration"]) > 0.1:              # 重跑过 timeline 却没重新渲染：互动点和字幕会整体错位
            raise ValueError(f"课时 {uid} 成片 {dv:.2f} 秒与时间轴 {tl['duration']:.2f} 秒不一致，请先重新渲染再导出")
        sync(mp4, dist / "media" / f"{uid}.mp4")
        poster = out / f"{uid}_poster.jpg"
        if poster.exists():
            sync(poster, dist / "media" / f"{uid}.jpg")
        entry.update({
            "available": True, "duration": tl["duration"], "video": f"media/{uid}.mp4",
            "poster": f"media/{uid}.jpg" if poster.exists() else "",
            "modules": [{k: m[k] for k in ("code", "title", "title_en", "start", "end")} for m in tl["modules"]],
            "anchors": [{k: a[k] for k in ("code", "time", "pause", "questions", "replay")} for a in tl["anchors"]],
            "captions": [x for c in tl["captions"] for x in split_cap(cap_out(c))],
        })
        vids = {}
        for lg in VIDEO_LANGS:                          # 分语言成片：时长必须与时间轴一致（互动点、字幕共用）
            lv = out / f"{uid}.{lg}.mp4"
            if not lv.exists():
                continue
            if abs(lib.ffprobe_duration(lv) - tl["duration"]) > 0.1:
                raise ValueError(f"课时 {uid} 的 {lg} 版成片与时间轴时长不一致，请重新渲染")
            sync(lv, dist / "media" / f"{uid}-{lg}.mp4")
            lp = out / f"{uid}.{lg}_poster.jpg"
            if lp.exists():
                sync(lp, dist / "media" / f"{uid}-{lg}.jpg")
            vids[lg] = {"video": f"media/{uid}-{lg}.mp4", "poster": f"media/{uid}-{lg}.jpg" if lp.exists() else entry["poster"]}
        if vids:
            entry["videos"] = vids
    return entry


def ui_packs(dist: Path) -> dict:
    ui = lib.read_json(UI)
    (dist / "i18n").mkdir(parents=True, exist_ok=True)
    packs = {lg: {k: v.get(lg, v["en"]) for k, v in ui.items()} for lg in LANGS}
    tr = lib.read_json(CONTENT) if CONTENT.exists() else {}
    for lg, p in packs.items():
        t = {z: v[lg] for z, v in tr.items() if v.get(lg)}
        (dist / "i18n" / f"{lg}.js").write_text(
            "/* 由 tools/export_player.py 从 player/i18n/ui.json、content.json 生成，请勿手改 */\nwindow.WM_I18N = window.WM_I18N || {};\n"
            f"window.WM_I18N.{lg} = " + json.dumps(p, ensure_ascii=False, indent=1) + ";\n"
            "window.WM_TR = window.WM_TR || {};\n"
            f"window.WM_TR.{lg} = " + json.dumps(t, ensure_ascii=False, indent=0) + ";\n", encoding="utf-8")
        packs[lg] = dict(p, _tr=t)
    return packs


def outline(root: Path, dist: Path, units: dict) -> tuple[list, list, dict]:
    """课程首页大纲：已制作的课链接到课时（标题、时长取课时本身），未制作的显示“即将上线”。"""
    path = root / "data" / "outline.json"
    if not path.exists():
        order = sorted(units.values(), key=lambda u: u["lesson"])
        return [], [{"n": i + 1, "stage": None, "unit": u["id"], "title": u["title"], "title_en": u["title_en"],
                     "scene": "", "scene_en": "", "gain": "", "gain_en": "", "quote": "", "thumb": ""}
                    for i, u in enumerate(order)], {}
    o = lib.read_json(path)
    out, keep = [], set()
    for i, l in enumerate(o["lessons"]):
        n, u = i + 1, units.get(l.get("unit") or "")
        thumb = ""
        if l.get("scene_img"):
            src = root / "shared" / "storyboard" / f"{l['scene_img']}.png"
            dst = dist / "img" / f"scene-{n}.jpg"
            if src.exists():
                if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    import subprocess
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", "scale=960:-2", "-q:v", "4", str(dst)],
                                   check=True)
                thumb = f"img/scene-{n}.jpg"
                keep.add(dst.name)
        out.append({"n": n, "stage": l.get("stage"), "unit": u["id"] if u else None,
                    "title": u["title"] if u else l["title"], "title_en": u["title_en"] if u else l.get("title_en", ""),
                    "scene": l.get("scene", ""), "scene_en": l.get("scene_en", ""), "gain": l.get("gain", ""),
                    "gain_en": l.get("gain_en", ""), "quote": l.get("quote", ""), "thumb": thumb})
    for old in (dist / "img").glob("scene-*.jpg"):     # 大纲调整后，旧课号的缩略图删掉
        if old.name not in keep:
            old.unlink()
    return o.get("stages", []), out, {k: o[k] for k in ("intro", "intro_en") if o.get(k)}


def extras(root: Path, dist: Path, uid: str) -> list:
    """课时附加内容（data/extras.json，如“动画精讲”）：视频复制到 media/<课时>-x<序号>.mp4，按 poster_at 截封面。"""
    path = root / "data" / "extras.json"
    items = lib.read_json(path).get(uid, []) if path.exists() else []
    out = []
    for k, x in enumerate(items, 1):
        src = root / x["src"]
        if not src.exists():
            raise FileNotFoundError(f"课时 {uid} 的附加视频不存在：{src}")
        mp4, jpg = dist / "media" / f"{uid}-x{k}.mp4", dist / "media" / f"{uid}-x{k}.jpg"
        sync(src, mp4)
        if not jpg.exists() or jpg.stat().st_mtime < src.stat().st_mtime:
            import subprocess
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(x.get("poster_at", 1.0)), "-i", str(src), "-frames:v", "1",
                            "-vf", "scale=960:-2", "-q:v", "4", str(jpg)], check=True)
        out.append({"title": x["title"], "title_en": x.get("title_en", ""), "desc": x.get("desc", ""), "desc_en": x.get("desc_en", ""),
                    "video": f"media/{uid}-x{k}.mp4", "poster": f"media/{uid}-x{k}.jpg", "duration": round(lib.ffprobe_duration(src), 2)})
    return out


def featured(root: Path, units: dict) -> dict:
    """首页主推的样例课（data/featured.json）：可切换语言 = 中文 + 已有的分语言成片。"""
    f = root / "data" / "featured.json"
    if not f.exists():
        return {}
    uid = lib.read_json(f).get("unit", "")
    u = units.get(uid)
    if not u or not u.get("available"):
        return {}
    return {"unit": uid, "langs": ["zh"] + [lg for lg in VIDEO_LANGS if lg in u.get("videos", {})]}


def fonts(dist: Path, text: str) -> None:
    import build_comp
    (dist / "fonts").mkdir(parents=True, exist_ok=True)
    chars = "".join(sorted(set(text) | {chr(i) for i in range(32, 127)} | set("·—–“”‘’…×✓↺→←‹›▶，。、；：？！（）《》【】")))
    for name, src in (("ui-sans-400.woff2", "NotoSansSC-Regular.otf"), ("ui-sans-700.woff2", "NotoSansSC-Bold.otf"),
                      ("ui-serif-400.woff2", "NotoSerifSC-Regular.otf"), ("ui-serif-700.woff2", "NotoSerifSC-Bold.otf")):
        build_comp.subset_font(FONTS / src, dist / "fonts" / name, chars)
    sync(FONTS / "InterVariable-latin.woff2", dist / "fonts" / "ui-en.woff2")
    for lic in FONTS.glob("*LICENSE*"):
        sync(lic, dist / "fonts" / lic.name)


def main(root: Path = lib.ROOT, dist: Path = DIST, script=None, src: Path = SRC) -> dict:
    if script is None:
        sys.path.insert(0, str(lib.DATA))
        import script_src as script
    dist.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.suffix in (".html", ".css", ".js"):
            sync(f, dist / f.name)
    packs = ui_packs(dist)
    questions = lib.read_json(root / "data" / "questions.json")
    units, lessons = {}, {}
    for u in script.UNITS:
        uid = u.d["id"]
        units[uid] = unit_entry(root, dist, uid)
        units[uid]["extras"] = extras(root, dist, uid) if units[uid]["available"] else []
        lessons.setdefault(units[uid]["lesson"], []).append(uid)
    used = {q for u in units.values() for a in u["anchors"] for q in a["questions"]}
    c = script.COURSE
    stages, ol, intro = outline(root, dist, units)
    if TEACHER.exists():
        sync(TEACHER, dist / "img" / "teacher.png")
    if WECHAT_QR.exists():
        sync(WECHAT_QR, dist / "img" / "wechat_qr.png")
    else:                                   # 二维码撤掉了：旧的也删掉，页面据此隐藏“了解课程定制”入口
        (dist / "img" / "wechat_qr.png").unlink(missing_ok=True)
    data = {
        "course": {"title": c["title"], "title_en": c["title_en"], "brand": c.get("brand", ""),
                   "intro": intro.get("intro", c.get("intro", "")), "intro_en": intro.get("intro_en", c.get("intro_en", "")),
                   "cast": {k: {"zh": v["zh"], "en": v["en"]} for k, v in script.CAST.items()}},
        "lessons": [{"n": n, "units": ids} for n, ids in sorted(lessons.items())],
        "units": units,
        "stages": stages,
        "contact": {"wechat_qr": "img/wechat_qr.png" if WECHAT_QR.exists() else ""},
        "outline": ol,
        "featured": featured(root, units),
        "questions": {k: {kk: vv for kk, vv in v.items() if kk != "unit"} for k, v in questions.items() if k in used},
    }
    used_media = {Path(p).name for u in units.values() for p in [u.get("video", ""), u.get("poster", "")] + [v for x in u.get("extras", []) for v in (x["video"], x["poster"])]
                  + [v for x in u.get("videos", {}).values() for v in (x["video"], x["poster"])] if p}
    for old in (dist / "media").glob("*") if (dist / "media").exists() else []:
        if old.name not in used_media:          # 撤掉的附加视频、测试残留：旧版不留在交付物里
            old.unlink()
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (dist / "course.js").write_text("/* 由 tools/export_player.py 生成，请勿手改 */\nwindow.COURSE = " + body + ";\n", encoding="utf-8")
    page = "".join((src / f).read_text(encoding="utf-8") for f in ("index.html", "app.js", "player.js", "quiz.js"))
    fonts(dist, body + json.dumps(packs, ensure_ascii=False) + page)
    ok = [u for u in units.values() if u["available"]]
    readme_text = README.format(brand=c.get("brand") or "Course", title=c.get("title") or "Interactive Course", avail=len(ok))
    (dist / "使用说明.txt").write_text(readme_text, encoding="utf-8")
    size = sum(f.stat().st_size for f in (dist / "media").glob("*")) / 1e6 if (dist / "media").exists() else 0
    print(f"已导出 {dist}：可播放课时 {len(ok)}/{len(units)}（{', '.join(u['id'] for u in ok) or '无'}），"
          f"题目 {len(data['questions'])} 道，媒体 {size:.0f} MB")
    return data


if __name__ == "__main__":
    main()
