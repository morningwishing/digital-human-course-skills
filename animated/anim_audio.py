# -*- coding: utf-8 -*-
"""通用：任一课时的动画版声音 = 课程原声（旁白 + 对话，取自现有成片，时间轴不变）+ 原创合成配乐 + 转场音效。

用法：python animated/anim_audio.py <课时 id>   输出 animated/u<课时>-anim/assets/audio/mix.wav（-16 LUFS）
配乐和弦按“段落”切换（每个讲解 / 对话片段换一次），章节开头落钟声，章节转场和出题时加音效。
"""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_audio as B  # noqa: E402  复用和弦合成、钟声、混响、压低曲线

ROOT = HERE.parent
SFX = B.SFX
CYCLE = ["Dmaj9", "Bm11", "Gmaj7#11", "A6sus"]


def build(uid: str, voice_src: Path | None = None) -> Path:
    tl = json.loads((ROOT / "units" / uid / "prod" / "timeline.json").read_text(encoding="utf-8"))
    out_dir = HERE / f"u{uid}-anim" / "assets" / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    voice_wav = out_dir / "lesson_voice.wav"
    src = voice_src or (ROOT / "units" / uid / "out" / f"{uid}.mp4")
    if not voice_wav.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", str(B.SR), str(voice_wav)], check=True)
    dur = tl["duration"]
    B.DUR, B.N = dur, int(B.SR * dur)
    prog, k = [(0.0, "Dmaj9")], 0
    for c in tl["cues"]:
        if c["kind"] in ("VO", "AV") and c["start"] > 1:
            k += 1
            prog.append((round(c["start"] - 0.2, 2), CYCLE[k % 4] if c["kind"] != "QZ" else "Em9"))
        if c["kind"] == "QZ":
            prog.append((round(c["start"] - 0.3, 2), "Em9"))
    prog.sort()
    mods = [m["start"] for m in tl["modules"]]
    B.PROG = prog
    B.BELLS = [(0.7, 78)] + [(t + 0.1, 76 + (i % 2) * 2) for i, t in enumerate(mods[1:])] + [(mods[-1] + 1.6, 81)]
    fx = [("whoosh-cinematic", 0.10, -16)] + [("whoosh", t - 0.1, -13) for t in mods[1:]]
    fx += [("pop", c["start"] + 0.06, -16) for c in tl["cues"] if c["layout"]["type"] == "quiz_intro"]
    voice = np.zeros((B.N, 2))
    B.place(voice, B.load(voice_wav), 0.0)
    music = B.reverb(B.pad() + B.bells())
    t = np.arange(B.N) / B.SR
    fade = np.clip(t / 0.8, 0, 1) * np.clip((dur - t) / 3.0, 0, 1)
    music *= (B.duck_curve(voice) * fade)[:, None] * 0.55
    sfx = np.zeros((B.N, 2))
    for name, t0, db in fx:
        B.place(sfx, B.load(SFX / f"{name}.mp3"), t0, db)
    mix = voice + music + sfx * fade[:, None]
    tmp = out_dir / "mix_raw.wav"
    pcm = (np.clip(mix / max(1.0, np.abs(mix).max()), -1, 1) * 32767).astype("<i2")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(B.SR); w.writeframes(pcm.tobytes())
    out = out_dir / "mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(B.SR), str(out)], check=True)
    tmp.unlink()
    return out


if __name__ == "__main__":
    print("完成", build(sys.argv[1]))
