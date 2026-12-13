# -*- coding: utf-8 -*-
"""第 6 课讲师素材：把蝉镜原片（shared/clips/raw_l6/<语言>/PIP-2-*.mp4，思妍-教育，绿幕）抠成透明 VP9，
放进对应语言的工程（中文 l6-full，其余 l6-<语言>）。文件名与原来一致，工程 HTML 不用改。

取景（2026-10-18 按思妍在 1920×1080 画面里的位置标定：头顶 y≈92，人物中心 x≈960）：
  讲解小窗（只露脸）：crop=380:380:762:72
  开场 / 结尾半身（露出胸前的手，下沿由工程 CSS 渐隐）：crop=620:740:656:62
用法：python animated/l6_clips.py [语言...]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "shared" / "clips" / "raw_l6"
FACE = "crop=380:380:762:72"
BUST = "crop=620:740:656:62"
KEY = "chromakey=0x00B140:0.12:0.08,despill=type=green,format=yuva420p"
# 目标文件：(原片, 裁切, 截取秒数 None=整段)
PLAN = {"bust_a.webm": ("PIP-2-a", BUST, 10.2), "face_a.webm": ("PIP-2-a", FACE, None),
        "face_b.webm": ("PIP-2-b", FACE, None), "bust_c.webm": ("PIP-2-c", BUST, None)}


def build(lang: str) -> None:
    dst = HERE / ("l6-full" if lang == "zh" else f"l6-{lang}") / "assets" / "clips"
    dst.mkdir(parents=True, exist_ok=True)
    for name, (stem, crop, dur) in PLAN.items():
        src = RAW / lang / f"{stem}.mp4"
        if name == "bust_a.webm" and (RAW / lang / "PIP-2-a0.mp4").exists():   # 开场半身像：有单独重做的 a0 就用它
            src, dur = RAW / lang / "PIP-2-a0.mp4", None
        if not src.exists():
            raise SystemExit(f"缺少原片 {src}（先运行 l6_avatar.py）")
        cmd = ["ffmpeg", "-v", "error", "-y"] + (["-t", str(dur)] if dur else []) + ["-i", str(src), "-an", "-vf", f"{crop},{KEY}",
               "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28", "-auto-alt-ref", "0", str(dst / name)]
        subprocess.run(cmd, check=True)
    print(f"{lang}：已生成 {len(PLAN)} 个讲师素材 → {dst}")


if __name__ == "__main__":
    for lg in (sys.argv[1:] or ["zh", "en", "ja", "ko"]):
        build(lg)
