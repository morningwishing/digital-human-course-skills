# -*- coding: utf-8 -*-
"""第 6 课外语配音（英、日、韩）：讲师口播逐句合成，每句对齐原中文句子的起点，动画时间轴不变。
四种语言（中、英、日、韩）统一用小何 2.0（2026-10-18 用户试听后选定，讲师同一个声音）；日韩请求里要指定语言。
中文版也按原句起点重新合成（原 Vivi 音轨 lesson_voice.wav 保留作备份）。
日、韩讲稿取 player/i18n/content.json 的译文（与字幕同一份文字）。

做法：每句可用时长 = 本句起点到下一句起点（最后一句到本段结束前 0.15 秒）；读得长就提高语速（英文最多 1.25 倍，日韩最多 1.3 倍），
仍放不下的列出来，人工精简译文。对话段本来就是英文原声，保留不动。
输出（animated/l6-<语言>/assets/audio/）：
  voice_<语言>.wav     完整人声轨 = 原音轨去掉中文讲解 + 外语讲解
  voice_<语言>.json    每句的实际起止时间
  narration/<job>.wav  每段讲师原片（PIP 任务）时间范围内的外语讲解，给蝉镜对口型用
用法：python animated/l6_voice.py <en|ja|ko> [--dry]     --dry 只用缓存、不调用配音接口
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))

VOICES = {"zh": "chanjing:C-CASE-c4248aeba101414c82e40a1909318559",     # 2026-10-18 定稿：思妍原配“温柔爽朗女声”（蝉镜配音）
          "en": "zh_female_xiaohe_uranus_bigtts", "ja": "zh_female_xiaohe_uranus_bigtts", "ko": "zh_female_xiaohe_uranus_bigtts"}   # 2026-10-18 用户确认：英语、日语用小何 2.0（韩语待定）
# 结尾一段沿用 9 秒小样的录音（已按它生成过思妍口型，复用可省一次对口型费用）
REUSE = {"zh": ("2-26", ROOT / "review" / "试听" / "思妍声音对比" / "小样" / "PIP-2-c_思妍默认声音.wav", 174.342)}
MAX = {"zh": 1.25, "en": 1.3, "ja": 1.3, "ko": 1.3}
# 起始语速：小何读日语 1.0 倍约 6.7 拍/秒，偏快；初学者课程放慢到 0.9 倍，放不下的句子再提速（2026-10-19 用户：日语偏快）
BASE = {"ja": 0.9}
# 个别句子单独放慢（2026-10-19 用户：韩语最后一段太快；译文已精简，这两句从 1.24 倍压回 0.92 倍）
SLOW = {"ko": {"기억하세요. 운임 부담과 위험 이전은 별개입니다.": 0.92, "다음 시간에는 대금을 안전하게 받는 방법을 봅니다.": 0.92}}
# 配音读法：日语模式下字母缩写和个别术语读不准（2026-10-18 语音识别核对发现），合成时换成读音明确的写法
SAY = {"zh": {"EXW": "E.X.W.", "FOB": "F.O.B.", "CIF": "C.I.F."},   # 2026-10-18 用户试听后选“加点”写法：思妍原声把连写缩写当单词读
       "ja": {"EXW": "イーエックスダブリュー", "FOB": "エフオービー", "CIF": "シーアイエフ", "ICC": "アイシーシー",
              "仕向港": "しむけこう", "積出港": "積み出し港", "通関": "つーかん", "思妍": "スーイェン", "要注意": "ようちゅうい"}}
SR = 48000
CACHE = ROOT / "work" / "l6_tts"
LANG, VOICE, MAX_SPEED, OUT = "en", VOICES["en"], 1.25, HERE / "l6-en" / "assets" / "audio"


def synth(text: str, speed: float, dry: bool) -> Path:
    key = hashlib.sha1(f"{VOICE}|{speed:.3f}|{text}".encode("utf-8")).hexdigest()[:16]
    mp3 = CACHE / f"{key}.mp3"
    old = ROOT / "work" / "l6_en_tts" / f"{key}.mp3"          # 英文版早先的缓存，不重复付费
    if not mp3.exists() and old.exists():
        mp3.write_bytes(old.read_bytes())
    if not mp3.exists():
        if dry:
            raise SystemExit(f"缓存里没有：{text}（去掉 --dry 才会调用配音接口）")
        mp3.write_bytes(request(text, speed))
    return mp3


def request(text: str, speed: float) -> bytes:
    if VOICE.startswith("chanjing:"):                 # 蝉镜配音接口（数字人的原配声音）
        import requests
        import chanjing_api
        c = chanjing_api.Client.from_env()
        c.http = requests.Session()
        d = c.wait_audio(c.create_audio_task(VOICE.split(":", 1)[1], text, round(speed, 2)))
        return requests.get(d["full"]["url"], timeout=60).content
    import uuid
    import requests
    import lib
    from volc_tts import URL, SAMPLE_RATE, parse_audio
    rp = {"text": text, "speaker": VOICE, "audio_params": {"format": "mp3", "sample_rate": SAMPLE_RATE, "speech_rate": round((speed - 1.0) * 100)}}
    if LANG in ("ja", "ko"):
        rp["additions"] = json.dumps({"explicit_language": LANG})      # 不指定语言时这些音色读日韩不出声
    key = lib.env("VOLC_API_KEY")
    r = requests.post(URL, timeout=60, stream=True, json={"user": {"uid": "course-pipeline"}, "req_params": rp},
                      headers={"X-Api-Key": key, "X-Api-Resource-Id": lib.env("VOLC_TTS_RESOURCE_ID"),
                               "X-Api-Request-Id": str(uuid.uuid4()), "Content-Type": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"配音请求失败 HTTP {r.status_code}：{r.text[:200].replace(key, '***')}")
    audio = parse_audio(r.iter_lines())
    if not audio:
        raise RuntimeError(f"配音接口没有返回音频：{text[:20]}")
    return audio


def load(p: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).copy()
    nz = np.flatnonzero(np.abs(a) > 0.01)                 # 去掉合成音频首尾的静音，起点才准
    return a[max(0, nz[0] - int(0.02 * SR)): nz[-1] + int(0.05 * SR)] if len(nz) else a


def write(p: Path, a: np.ndarray, ch: int = 2) -> None:
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2")
    if ch == 2:
        pcm = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def main(dry: bool = False) -> None:
    tl = json.loads((ROOT / "units" / "2" / "prod" / "timeline.json").read_text(encoding="utf-8"))
    CACHE.mkdir(parents=True, exist_ok=True)
    (OUT / "narration").mkdir(parents=True, exist_ok=True)
    src = HERE / "l6-full" / "assets" / "audio" / "lesson_voice.wav"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    base = np.frombuffer(raw, np.float32).copy()
    en = np.zeros_like(base)
    cues = tl["cues"]
    tr = json.loads((ROOT / "player" / "i18n" / "content.json").read_text(encoding="utf-8"))
    rows, over = [], []
    for ci, c in enumerate(cues):
        if c["kind"] not in ("VO", "AV"):
            continue
        sp = c.get("spans") or [[c["start"], c["start"] + c["speech"]]]
        end = c["start"] + c["speech"] + 0.25
        base[int(c["start"] * SR) - int(0.05 * SR): int(end * SR)] = 0          # 去掉这段中文讲解
        if LANG in REUSE and c["id"] == REUSE[LANG][0]:   # 沿用已有录音（与已生成的口型画面一致）
            rw = REUSE[LANG][1]
            ra = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(rw), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
            i0 = int(REUSE[LANG][2] * SR)
            en[i0:i0 + len(ra)] = ra[: len(en) - i0]
            rows.append({"cue": c["id"], "reuse": str(rw)})
            continue
        for k, (s0, s1) in enumerate(sp):
            text = c["zh"][k] if LANG == "zh" else c["en"][k] if LANG == "en" else tr[c["zh"][k]][LANG]
            say = text
            for w, r in SAY.get(LANG, {}).items():   # 只改送去配音的文字（字幕、画面仍用原写法）
                say = say.replace(w, r)
            avail = (sp[k + 1][0] if k + 1 < len(sp) else end) - s0 - 0.15
            speed = SLOW.get(LANG, {}).get(text, BASE.get(LANG, 1.0))
            a = load(synth(say, speed, dry))
            for _ in range(3):                 # 接口语速参数与实际快慢不成正比：合成后再量，还长就继续提速
                if len(a) / SR <= avail or speed >= MAX_SPEED:
                    break
                speed = min(MAX_SPEED, round(speed * len(a) / SR / avail * 1.03, 3))
                a = load(synth(say, speed, dry))
            d = len(a) / SR
            if d > avail + 0.12:          # 超出 0.12 秒以内只占句间停顿，听不出来
                over.append((c["id"], k, text, round(d, 2), round(avail, 2)))
            i0 = int(s0 * SR)
            en[i0:i0 + len(a)] += a[: len(en) - i0]
            rows.append({"cue": c["id"], "k": k, LANG: text, "zh": c["zh"][k], "t0": round(s0, 3), "t1": round(s0 + d, 3), "speed": speed})
    mix = base + en
    write(OUT / f"voice_{LANG}.wav", mix)
    (OUT / f"voice_{LANG}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    # 蝉镜对口型用：每段讲师原片时间范围内的英文讲解（只含讲师，不含对话）
    for j in json.loads((ROOT / "shared" / "clips" / "pip_jobs.json").read_text(encoding="utf-8"))["jobs"]:
        if j["unit"] == "2":
            seg = en[int(j["start"] * SR): int(j["end"] * SR)]
            write(OUT / "narration" / f"{j['stem']}.wav", seg, ch=1)
    sp_ = [r.get("speed", 1.0) for r in rows]
    print(f"{LANG} 讲解 {len(rows)} 句；提速的 {sum(1 for x in sp_ if x > 1)} 句（最快 {max(sp_):.2f} 倍）")
    for o in over:
        print("放不下：", o)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    LANG = args[0] if args else "en"
    VOICE, MAX_SPEED, OUT = VOICES[LANG], MAX[LANG], HERE / (f"l6-{LANG}" if LANG != "zh" else "l6-full") / "assets" / "audio"
    main("--dry" in sys.argv)
