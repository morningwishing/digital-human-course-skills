"""cues.json + 真实音频时长 → units/<课时>/prod/timeline.json（合成与播放器共用的唯一时间轴）。

用法：python tools/timeline.py <课时> [--allow-estimate]
规则：
  - 每个 cue 时长 = 音频时长 + hold + 间隔 gap；AV 段优先用蝉镜导入后的 shared/clips/<stem>.webm 时长；
  - QZ 互动点 = 固定定格 2 秒，不加 gap；播放器停在定格开始后 0.8 秒处；
  - 缺音频直接报错（除非 --allow-estimate，仅用于配音未齐时的版式预览）；
  - 句级时间 = 配音 json 的 spans 换算成绝对秒；情景对话"只听"阶段的字幕标记 hidden。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

LEAD = 0.6          # 片头留白
TAIL = 1.2          # 片尾留白
PAUSE_AT = 0.8      # 定格帧淡入 0.3 秒，停在 0.8 秒处画面已稳定


def audio_info(root: Path, stem: str) -> tuple[float | None, list, str]:
    """返回 (时长, 句级 spans, 来源)。"""
    meta = root / "shared" / "audio" / f"{stem}.json"
    info = lib.read_json(meta) if meta.exists() else {}
    clip = root / "shared" / "clips" / f"{stem}.webm"
    if stem.startswith("AV-") and clip.exists():
        return lib.ffprobe_duration(clip), info.get("spans", []), "clip"
    mp3 = root / "shared" / "audio" / f"{stem}.mp3"
    if mp3.exists():
        d = info.get("duration") or lib.ffprobe_duration(mp3)
        return d, info.get("spans", []), "tts"
    return None, [], "missing"


def _default_dialogue_mod() -> str:
    try:
        sys.path.insert(0, str(lib.DATA))
        import script_src
        return script_src.DIALOGUE_MOD
    except (ImportError, AttributeError):
        return "m3"


def build(uid: str, allow_estimate: bool = False, root: Path = lib.ROOT, dialogue_mod: str | None = None) -> dict:
    dialogue_mod = dialogue_mod or _default_dialogue_mod()
    prod = root / "units" / uid / "prod"
    src = lib.read_json(prod / "cues.json")
    gap = src.get("gap", 0.45)
    t, cues, missing = LEAD, [], []
    for c in src["cues"]:
        if c["kind"] == "QZ":
            d, spans, how = c["est"], [], "fixed"
        else:
            d, spans, how = audio_info(root, c["audio"][0])
            if d is None:
                missing.append(c["audio"][0])
                d, how = c["est"], "estimate"
        start = t
        end = start + d + c.get("hold", 0.0) + (0 if c["kind"] == "QZ" else gap)
        abs_spans = [[round(start + a, 3), round(start + b, 3)] for a, b in spans] if spans else \
            ([[round(start, 3), round(start + d, 3)]] if c["kind"] != "QZ" else [])
        cues.append({**c, "start": round(start, 3), "end": round(end, 3), "speech": round(d, 3),
                     "spans": abs_spans, "asrc": how})
        t = end
    if missing and not allow_estimate:
        sys.exit(f"缺少 {len(missing)} 段音频，不能生成时间轴（用 --allow-estimate 仅做版式预览）：{missing[:6]}")

    modules = []
    for m in src["modules"]:
        cs = [c for c in cues if c["mod"] == m["code"]]
        if cs:
            modules.append({**m, "start": cs[0]["start"], "end": cs[-1]["end"]})
    listen = [c for c in cues if c["kind"] == "CH" and c.get("phase") == "listen"]
    replay = [listen[0]["start"], listen[-1]["end"]] if listen else None
    anchors = []
    for c in cues:
        if c["kind"] == "QZ":
            rp = replay if (c["mod"] == dialogue_mod and c.get("replay")) else None
            anchors.append({"code": f"r{len(anchors) + 1}", "cue": c["id"], "time": c["start"], "hold": c["speech"],
                            "pause": round(c["start"] + PAUSE_AT, 3), "questions": c["questions"], "replay": rp})
    captions = []
    for c in cues:
        if c["kind"] == "QZ":
            continue
        for k, (a, b) in enumerate(c["spans"]):
            cap = {"t0": a, "t1": b, "zh": c["zh"][k] if k < len(c.get("zh", [])) else "",
                   "en": c["en"][k] if k < len(c.get("en", [])) else "", "cue": c["id"], "lang": c["lang"]}
            if c["kind"] == "CH":
                cap["who"] = c.get("who")
                if c.get("phase") == "listen":
                    cap["hidden"] = True          # 只听阶段不显示，答题前不泄题
            captions.append(cap)
    tl = {"unit": uid, "title": src["title"], "title_en": src["title_en"], "lesson": src["lesson"],
          "recap": src["recap"], "duration": round(t + TAIL, 3), "lead": LEAD, "gap": gap, "modules": modules,
          "anchors": anchors, "replay": replay, "dialogue": src["dialogue"], "cues": cues, "captions": captions,
          "estimated": sorted(set(missing)), "first_quiz": next((a["time"] for a in anchors if a["replay"]), None)}
    lib.write_json(prod / "timeline.json", tl)
    return tl


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    tl = build(args[0], "--allow-estimate" in args)
    print(f"课时 {tl['unit']}：总长 {int(tl['duration'] // 60)}:{tl['duration'] % 60:04.1f}，cue {len(tl['cues'])} 个，"
          f"互动点 {len(tl['anchors'])} 个，字幕 {len(tl['captions'])} 条"
          + (f"；⚠ 估算 {len(tl['estimated'])} 段" if tl["estimated"] else "；全部为实测时长"))
