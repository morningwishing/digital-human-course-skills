# -*- coding: utf-8 -*-
"""第 6 课全动画版的声音：课程原声（旁白 + 对话，取自现有成片，时间轴不变）+ 原创合成配乐 + 转场音效 → 一条混音。

旁白：shared/audio/VO-2-03..06.mp3（课程原录音，不改动），按分镜时间摆放。
配乐：numpy 合成的氛围铺底（和弦随段落切换，旁白时自动压低），带合成混响；原创、无版权问题。
音效：hyperframes 自带 Pixabay 音效（可商用、免署名）。
输出：l2-incoterms/assets/audio/mix.wav（-16 LUFS，48 kHz 立体声）。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve, butter, sosfiltfilt

SR = 48000
DUR = 185.112
N = int(SR * DUR)
ROOT = Path(__file__).resolve().parent
COURSE = ROOT.parent
SFX = Path(os.environ.get("COURSE_SFX_DIR") or COURSE / "assets" / "sfx")  # 音效随工作流包分发（Pixabay 授权），不依赖任何 Agent 插件
import os
LANG = os.environ.get("L6_LANG", "zh")   # zh / en / ja / ko；人声轨来自 l6_voice.py（四种语言统一用小何 2.0）
OUT = ROOT / (f"l6-{LANG}" if LANG != "zh" else "l6-full") / "assets" / "audio"
VOICE = OUT / f"voice_{LANG}.wav"        # 与 timeline.json 对齐的人声轨（原 Vivi 中文音轨 lesson_voice.wav 仅作备份）

# 音效：(文件, 开始秒, 增益 dB)。riser 的峰值落在 45.36 的急摇回上海；cinematic whoosh 峰值约在 2.6 秒处
O = 18.04   # 样片里 EXW 段从 3.20 秒开始，课里从 21.24 秒开始
FX = [("whoosh-cinematic", 0.10, -16), ("whoosh", 9.30, -13), ("whoosh-short", 10.95 + O, -15), ("whoosh-short", 17.15 + O, -15),
      ("chime", 29.70 + O, -14), ("whoosh-short", 34.50 + O, -15), ("riser", 45.36 + O - 10.03, -21), ("whoosh", 45.30 + O, -11),
      ("whoosh-short", 51.30 + O, -15), ("impact-bass-2", 63.59 + O - 0.55, -16), ("pop", 95.45, -16), ("whoosh", 99.40, -13),
      ("pop", 138.15, -16), ("whoosh-short", 142.40, -15), ("whoosh", 174.25, -13), ("chime", 178.0, -17)]

# 和弦（MIDI 音高）随段落切换：开场 / EXW / FOB / CIF / 注意 / 点题 / 收尾
CHORDS = {
    "Dmaj9": [50, 57, 61, 64, 66], "Bm11": [47, 54, 57, 62, 64], "Gmaj7#11": [43, 50, 54, 59, 61],
    "A6sus": [45, 52, 54, 59, 62], "Em9": [40, 47, 54, 55, 59],
}
PROG = [(0.0, "Dmaj9"), (9.3, "Bm11"), (10.6 + O, "Bm11"), (17.2 + O, "Gmaj7#11"), (25.5 + O, "A6sus"), (34.5 + O, "Dmaj9"),
        (41.0 + O, "Bm11"), (45.3 + O, "Em9"), (51.3 + O, "Gmaj7#11"), (57.9 + O, "A6sus"), (63.55 + O, "Dmaj9"), (83.0, "Gmaj7#11"),
        (95.3, "Em9"), (99.4, "A6sus"), (108.4, "Dmaj9"), (123.0, "Bm11"), (138.0, "Em9"), (142.3, "Gmaj7#11"), (158.5, "A6sus"),
        (174.2, "Dmaj9")]
# 钟声动机：在术语亮相和点题时落下（高八度的和弦音）
BELLS = [(0.7, 78), (9.5, 76), (3.92 + O, 81), (18.25 + O, 79), (35.62 + O, 81), (63.59 + O, 74), (63.85 + O, 81),
         (99.6, 76), (174.45, 78), (176.0, 81)]


def mtof(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def load(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def place(dst: np.ndarray, src: np.ndarray, t: float, gain_db: float = 0.0) -> None:
    i = int(round(t * SR))
    n = min(len(src), len(dst) - i)
    if n > 0:
        dst[i:i + n] += src[:n] * 10 ** (gain_db / 20)


def pad() -> np.ndarray:
    t = np.arange(N) / SR
    out = np.zeros((N, 2))
    rng = np.random.default_rng(7)
    for k, (t0, name) in enumerate(PROG):
        t1 = PROG[k + 1][0] if k + 1 < len(PROG) else DUR
        env = np.clip((t - t0) / 1.6, 0, 1) * np.clip((t1 + 1.8 - t) / 1.8, 0, 1)   # 交叉淡入淡出，和弦之间无缝
        env = env ** 1.5
        if not env.any():
            continue
        for j, m in enumerate(CHORDS[name]):
            f = mtof(m)
            for det, pan in ((-5, 0.25), (0, 0.5), (5, 0.75)):           # 三个微失谐声部，左中右铺开
                ph = rng.uniform(0, 2 * np.pi)
                ff = f * 2 ** (det / 1200)
                trem = 1 + 0.12 * np.sin(2 * np.pi * (0.11 + 0.03 * j) * t + ph)
                v = (np.sin(2 * np.pi * ff * t + ph) + 0.28 * np.sin(4 * np.pi * ff * t + ph * 1.3)
                     + 0.08 * np.sin(6 * np.pi * ff * t)) * trem * env
                w = 0.055 / (1 + 0.15 * j)
                out[:, 0] += v * w * np.cos(pan * np.pi / 2)
                out[:, 1] += v * w * np.sin(pan * np.pi / 2)
    # 低音：根音再低一个八度的柔和正弦，点题处加厚
    for k, (t0, name) in enumerate(PROG):
        t1 = PROG[k + 1][0] if k + 1 < len(PROG) else DUR
        env = (np.clip((t - t0) / 2.0, 0, 1) * np.clip((t1 + 1.5 - t) / 1.5, 0, 1)) ** 2
        f = mtof(CHORDS[name][0] - 12)
        amp = 0.09 if t0 >= 63 else 0.05
        v = np.sin(2 * np.pi * f * t) * env * amp
        out += v[:, None]
    sos = butter(2, 2600, "low", fs=SR, output="sos")                    # 去掉合成器的毛刺高频，声音更暖
    return sosfiltfilt(sos, out, axis=0)


def bells() -> np.ndarray:
    out = np.zeros((N, 2))
    for t0, m in BELLS:
        f = mtof(m)
        n = int(SR * 4.0)
        tt = np.arange(n) / SR
        v = sum(a * np.sin(2 * np.pi * f * r * tt) * np.exp(-tt * d)
                for r, a, d in ((1, 1.0, 1.1), (2.76, 0.35, 2.4), (5.4, 0.16, 4.5), (8.93, 0.06, 7.0)))
        v *= np.clip(tt / 0.004, 0, 1) * 0.07
        pan = 0.35 if m % 2 else 0.65
        place(out, np.stack([v * np.cos(pan * np.pi / 2), v * np.sin(pan * np.pi / 2)], 1), t0)
    return out


def reverb(x: np.ndarray, secs: float = 3.2, decay: float = 1.6, wet: float = 0.45) -> np.ndarray:
    rng = np.random.default_rng(11)
    n = int(SR * secs)
    tt = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-tt / decay)[:, None]
    ir[: int(SR * 0.02)] *= np.linspace(0, 1, int(SR * 0.02))[:, None]
    ir /= np.sqrt((ir ** 2).sum(0))
    y = np.stack([fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], 1)
    return x * (1 - wet) + y * wet


def duck_curve(voice: np.ndarray) -> np.ndarray:
    """旁白在说话时配乐压低 16 dB，起落 0.25 / 0.6 秒，单句之间不来回抽动。"""
    hop = SR // 100
    e = np.sqrt(np.convolve((voice ** 2).mean(1), np.ones(hop) / hop, "same"))[::hop]
    on = e > 0.01
    # 0.5 秒以内的停顿视为同一句
    k = int(0.5 * 100)
    on = np.convolve(on.astype(float), np.ones(k), "same") > 0
    target = np.where(on, 10 ** (-16 / 20), 1.0)
    g = np.empty_like(target)
    g[0] = 1.0
    for i in range(1, len(target)):
        a = 0.04 if target[i] < g[i - 1] else 0.017                       # 压下快、回升慢
        g[i] = g[i - 1] + (target[i] - g[i - 1]) * a
    return np.interp(np.arange(N) / SR, np.arange(len(g)) / 100, g)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    voice = np.zeros((N, 2))
    place(voice, load(VOICE), 0.0)
    music = reverb(pad() + bells())
    t = np.arange(N) / SR
    fade = np.clip(t / 0.8, 0, 1) * np.clip((DUR - t) / 3.0, 0, 1)        # 片头淡入、片尾 3 秒淡出
    music *= (duck_curve(voice) * fade)[:, None] * 0.55
    fx = np.zeros((N, 2))
    for name, t0, db in FX:
        place(fx, load(SFX / f"{name}.mp3"), t0, db)
    fx *= fade[:, None]
    mix = voice + music + fx
    tmp = OUT / "mix_raw.wav"
    import wave
    pcm = (np.clip(mix / max(1.0, np.abs(mix).max()), -1, 1) * 32767).astype("<i2")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-ar", str(SR), str(OUT / "mix.wav")], check=True)
    tmp.unlink()
    # 质检用分轨
    for nm, arr in (("stem_music_l6.wav", music), ("stem_voice_l6.wav", voice)):
        p = (np.clip(arr / max(1.0, np.abs(arr).max()), -1, 1) * 32767).astype("<i2")
        with wave.open(str(ROOT / nm), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(p.tobytes())
    print("完成", OUT / "mix.wav")


if __name__ == "__main__":
    main()
