"""讲稿 → cues.json / 配音任务 / 数字人任务 / 配图清单 / 题库 / 讲稿表。

用法：python tools/build_data.py
改讲稿只改 data/script_src.py，然后重跑本脚本。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "data"))
import lib  # noqa: E402

GAP = 0.45


def est(sentences: list[str], lang: str) -> float:
    """估算时长（秒）：中文按每秒 3.4 字，英文按每秒 2.6 词，句间 0.5 秒。"""
    if lang == "en":
        t = sum(len(s.split()) / 2.6 for s in sentences)
    else:
        t = sum(len(re.sub(r"[，。！？、：；“”（）\s]", "", s)) / 3.4 for s in sentences)
    return round(t + 0.5 * (len(sentences) - 1), 1)


def _cue_out(c: dict, uid: str, tts: dict, avatar: list) -> dict:
    k = c["kind"]
    item = {"id": c["id"], "mod": c["mod"], "kind": k, "layout": c["layout"], "img": c.get("img", []),
            "hold": c.get("hold", 0.0)}
    if k in ("AV", "VO"):
        if len(c["say"]) != len(c["en"]):
            raise ValueError(f"{c['id']}：配音 {len(c['say'])} 句，英文字幕 {len(c['en'])} 句，句数不一致")
        stem = f"{k}-{c['id']}"
        item.update(audio=[stem], zh=c["say"], en=c["en"], lang="zh", est=est(c["say"], "zh"))
        tts[stem] = {"stem": stem, "voice": "teacher", "lang": "zh", "sentences": c["say"], "unit": uid}
        if k == "AV":
            avatar.append({"stem": stem, "unit": uid, "audio": f"shared/audio/{stem}.mp3", "est": item["est"]})
    elif k == "CH":
        stem = c["stem"]
        item.update(audio=[stem], zh=c["zh"], en=[c["line"]], lang="en", who=c["who"], phase=c["phase"],
                    est=est([c["line"]], "en"))
        tts.setdefault(stem, {"stem": stem, "voice": c["who"], "lang": "en", "sentences": [c["line"]], "unit": uid})
    elif k == "QZ":
        item.update(audio=[], est=c["est"], questions=c["questions"], replay=c["replay"], lang="zh")
    return item


def build(s: ModuleType, root: Path = lib.ROOT) -> list:
    tts, avatar, img_use, questions, report = {}, [], {}, {}, []
    for u in s.UNITS:
        u = u.d
        uid = u["id"]
        out = [_cue_out(c, uid, tts, avatar) for c in u["cues"]]
        for c in out:
            for i in c["img"]:
                img_use.setdefault(i, []).append(c["id"])
        quiz_ids = {q for c in out if c["kind"] == "QZ" for q in c["questions"]}
        if quiz_ids != set(u["questions"]):
            raise ValueError(f"{uid}：互动点引用的题 {sorted(quiz_ids)} 与定义的题 {sorted(u['questions'])} 不一致")
        for qid, q in u["questions"].items():
            questions[qid] = {**q, "unit": uid}
        lib.write_json(root / "units" / uid / "prod" / "cues.json",
                       {"unit": uid, "title": u["title"], "title_en": u["title_en"], "lesson": u["lesson"],
                        "modules": u["modules"], "recap": u["recap"], "gap": GAP, "dialogue": u["dialogue"],
                        "cues": out})
        report.append((u, out))
    unknown = sorted(set(img_use) - set(s.IMAGES))
    if unknown:
        raise ValueError(f"配图 {unknown} 被使用，但没有写进 IMAGES 清单")
    lib.write_json(root / "shared" / "audio" / "tts_jobs.json", {"voices": s.VOICES, "jobs": list(tts.values())})
    lib.write_json(root / "shared" / "clips" / "avatar_jobs.json",
                   {"_说明": "讲师配音 → 蝉镜网页版上传音频驱动口型，见 docs/蝉镜操作说明.md", "jobs": avatar})
    lib.write_json(root / "shared" / "storyboard" / "images.json",
                   {k: {"brief": v, "used_by": img_use.get(k, [])} for k, v in s.IMAGES.items()})
    lib.write_json(root / "data" / "questions.json", questions)
    write_script_md(root / "review" / "SCRIPT.md", s, report, questions)
    return report


def mmss(t: float) -> str:
    return f"{int(t // 60)}:{int(round(t % 60)):02d}"


def write_script_md(path: Path, s: ModuleType, report: list, questions: dict) -> None:
    kind_cn = {"AV": "讲师出镜", "VO": "画外音", "CH": "对话", "QZ": "互动点"}
    lines = [f"# 讲稿 · {s.COURSE['title']}", "",
             "> 由 data/script_src.py 经 tools/build_data.py 生成。改讲稿请告诉我条目编号（如 1-07）。", "",
             "| 课时 | 标题 | 预计时长 | 互动点 | 题目 |", "|---|---|---|---|---|"]
    for u, out in report:
        dur = sum(c["est"] + c.get("hold", 0) + (0 if c["kind"] == "QZ" else GAP) for c in out)
        lines.append(f"| {u['id']} | {u['title']} | {mmss(dur)} | {sum(c['kind'] == 'QZ' for c in out)} | {len(u['questions'])} |")
    for u, out in report:
        lines += ["", f"## 课时 {u['id']} · {u['title']}（{u['title_en']}）"]
        mods = {m["code"]: m for m in u["modules"]}
        cur = None
        for c in out:
            if c["mod"] != cur:
                cur = c["mod"]
                lines += ["", f"### {mods[cur]['title']}", "", "| # | 类型 | 版式 | 配音 | 释义 / 字幕 |", "|---|---|---|---|---|"]
            n = c["id"].rsplit("-", 1)[1]
            lay = c["layout"]["type"] + (f"（{', '.join(c['img'])}）" if c["img"] else "")
            if c["kind"] == "QZ":
                say, sub = f"（定格 2 秒，弹题：{'、'.join(c['questions'])}）", ""
            elif c["kind"] == "CH":
                say, sub = f"[{s.CAST[c['who']]['en']}] {c['en'][0]}", c["zh"][0]
            else:
                say, sub = "<br>".join(c["zh"]), "<br>".join(c["en"])
            lines.append(f"| {n} | {kind_cn[c['kind']]} | {lay} | {say} | {sub} |")
        lines += ["", "### 题目", ""]
        for qid, q in u["questions"].items():
            lines.append(f"- **{qid}**（{q['kind']}）{q['stem']['zh']} / {q['stem']['en']}")
            for o in q.get("options", []):
                lines.append(f"  - {o['key']}. {o['text']}{'  ✔' if o['key'] == q['answer'] else ''}")
            for p in q.get("pairs", []):
                lines.append(f"  - {p['left']} ↔ {p['right']}")
            lines.append(f"  - 解析：{q['explain']['zh']}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import script_src
    build(script_src)
    print("已生成：cues.json、tts_jobs.json、avatar_jobs.json、images.json、questions.json、review/SCRIPT.md")
