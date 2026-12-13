# -*- coding: utf-8 -*-
"""把双语 srt 烧进视频（中文在上，第二行为对应语言），另存一份。

用法：
  python burn_subtitles.py <语言 zh|en|ja|ko> <母版或成片.mp4> <双语.srt> <输出.mp4> --fonts <含 NotoSans*.otf 的字体目录>
说明：
  - srt 每条 = 序号 / 时间 / 第 1 行中文 / 第 2 行外语；"只听"阶段不在 srt 里，自然没有字幕。
  - 字体：中文与英文用 Noto Sans SC，日语 Noto Sans JP，韩语 Noto Sans KR（按语种切换，避免缺字）。
  - 建议从高清母版烧入，避免对已压缩成片二次压缩；编码参数与成片一致：libx264 crf 23、-g 30、faststart、AAC 128k。
  - 加 --ai-label：同一次编码里加 AI 标识（开头 3 秒居中提示 + 全程右下角浅色“AI 生成”）并写入元数据；
    srt 填 - 表示只加标识不加字幕（例如宣传片，字幕已在画面里）。
  - 抽帧验证字幕时 ffmpeg 的 -ss 要放在 -i 之后，否则时间戳归零、字幕对不上。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

FONT2 = {"zh": "Noto Sans SC", "en": "Noto Sans SC", "ja": "Noto Sans JP", "ko": "Noto Sans KR"}
HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans SC,46,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3.2,1.2,2,140,140,46,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(s: str) -> str:
    h, m, sec, ms = map(int, re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", s).groups())
    return f"{h}:{m:02d}:{sec:02d}.{ms // 10:02d}"


def srt_to_ass(srt: Path, lang: str) -> str:
    ev = []
    for block in srt.read_text(encoding="utf-8").strip().split("\n\n"):
        ln = block.strip().split("\n")
        a, b = [x.strip() for x in ln[1].split("-->")]
        zh = ln[2]
        sec = ln[3] if len(ln) > 3 else ""
        txt = zh + (r"\N{\fn%s\fs36\b0\c&H8AC9E3&}%s" % (FONT2[lang], sec) if sec else "")
        ev.append(f"Dialogue: 0,{ts(a)},{ts(b)},Default,,0,0,0,,{txt}")
    return HEAD + "\n".join(ev) + "\n"


# AI 标识（《人工智能生成合成内容标识办法》）：起始画面显著提示 + 全程右下角淡角标
AI_STYLES = (
    "Style: AINote,Noto Sans SC,40,&H00FFFFFF,&H000000FF,&H66000000,&H66000000,-1,0,0,0,100,100,0,0,3,16,0,2,140,140,170,1\n"
    "Style: AIMark,Noto Sans SC,20,&H96A0C8D6,&H000000FF,&HFF000000,&HFF000000,-1,0,0,0,100,100,0,0,1,0,0,3,36,36,36,1\n"
)
AI_NOTE = "本视频含 AI 生成内容 · 讲师形象与配音由 AI 合成"


def add_ai_label(ass: str, dur: float, note_sec: float = 3.0, note_start: float = 0.0) -> str:
    """在 ass 里加两条：开头 note_sec 秒的居中提示条、全片右下角“AI 生成”（浅金灰、约 40% 不透明、无底框）。"""
    def t(x): return "%d:%02d:%05.2f" % (x // 3600, x % 3600 // 60, x % 60)
    end = t(dur)
    ass = ass.replace("\n[Events]", "\n" + AI_STYLES.rstrip("\n") + "\n\n[Events]", 1) if "Style: AINote" not in ass else ass
    ev = (f"Dialogue: 1,{t(note_start)},{t(note_start + note_sec)},AINote,,0,0,0,,{{\\fad(300,400)}}{AI_NOTE}\n"
          f"Dialogue: 1,0:00:00.00,{end},AIMark,,0,0,0,,AI 生成\n")
    return ass + ev


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def ai_meta(producer: str, produce_id: str) -> list[str]:
    """隐式标识：写进 mp4 元数据（AIGC 字段按 GB 45438-2025 的字段名，comment 里再写一份中文说明）。"""
    aigc = json.dumps({"Label": "1", "ContentProducer": producer, "ProduceID": produce_id,
                       "ContentPropagator": producer, "PropagateID": produce_id}, ensure_ascii=False)
    return ["-movflags", "+faststart+use_metadata_tags", "-metadata", f"AIGC={aigc}",
            "-metadata", f"comment=本视频含 AI 生成内容（讲师形象与配音由 AI 合成）；制作方：{producer}；内容编号：{produce_id}"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lang", choices=list(FONT2))
    ap.add_argument("video")
    ap.add_argument("srt")
    ap.add_argument("out")
    ap.add_argument("--fonts", required=True)
    ap.add_argument("--crf", default="23")
    ap.add_argument("--ai-label", action="store_true", help="同时加 AI 显式标识（开头提示 + 右下角角标）和隐式元数据")
    ap.add_argument("--note-start", type=float, default=0.0, help="开头提示从第几秒出现（片头有封面闪帧时用，避免压住封面）")
    ap.add_argument("--producer", default="", help="--ai-label 时写进元数据的制作方")
    ap.add_argument("--produce-id", default="", help="--ai-label 时写进元数据的内容编号")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:          # 在临时目录里跑，滤镜参数里不用写带盘符的路径
        td = Path(td)
        ass = srt_to_ass(Path(a.srt), a.lang) if a.srt != "-" else HEAD
        meta = ["-movflags", "+faststart"]
        if a.ai_label:
            ass = add_ai_label(ass, duration(Path(a.video)), note_start=a.note_start)
            meta = ai_meta(a.producer, a.produce_id or Path(a.out).stem)
        (td / "sub.ass").write_text(ass, encoding="utf-8-sig")
        shutil.copytree(a.fonts, td / "fonts")
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(a.video).resolve()), "-vf", "ass=sub.ass:fontsdir=fonts",
                        "-c:v", "libx264", "-preset", "medium", "-crf", a.crf, "-g", "30", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", *meta, "-sn", str(Path(a.out).resolve())],
                       cwd=td, check=True)
    print("完成：", a.out)


if __name__ == "__main__":
    main()
