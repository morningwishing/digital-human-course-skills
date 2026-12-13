"""成片后期：响度 -16 LUFS + 网页播放用 H.264 转码 + 封面帧 + 字幕交付文件。

用法：python tools/finish.py <课时> [raw]
输入默认 units/<课时>/out/<课时>_raw.mkv（render_segments.py 的产物）
输出 units/<课时>/out/：
  <课时>.mp4           libx264 CRF 24、-g 30（每秒一个关键帧，播放器跳转快）、faststart、AAC 128k，不内封字幕
  <课时>_poster.jpg    封面（开场标题完整出现的一帧）
  <课时>.zh-en.srt/.vtt 字幕交付文件（对话"只听"阶段不写入，避免泄题）
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

SUB_SUFFIX = "zh-en"
FPS = 30


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", check=True).stderr


def ts(t: float, sep=",") -> str:
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}{sep}{int(round((s - int(s)) * 1000)):03d}"


def subtitles(captions: list[dict]) -> tuple[str, str]:
    caps = [c for c in captions if not c.get("hidden")]
    srt, vtt = [], ["WEBVTT", ""]
    for k, c in enumerate(caps, 1):
        lines = [x for x in (c.get("zh"), c.get("en")) if x]
        srt += [str(k), f"{ts(c['t0'])} --> {ts(c['t1'])}", *lines, ""]
        vtt += [f"{ts(c['t0'], '.')} --> {ts(c['t1'], '.')}", *lines, ""]
    return "\n".join(srt), "\n".join(vtt)


def main(uid: str, raw: Path | None = None, root: Path = lib.ROOT) -> Path:
    out = root / "units" / uid / "out"
    raw = raw or out / f"{uid}_raw.mkv"
    tl = lib.read_json(root / "units" / uid / "prod" / "timeline.json")
    st = run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", st, re.S).group(0))
    af = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
          f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    dst = out / f"{uid}.mp4"
    # raw.mkv 的时间戳只有毫秒精度（33/33/34 ms 交替），不强制恒定帧率会被推断成 30.15 帧/秒并挤出一个双倍间隔
    run(["ffmpeg", "-y", "-hide_banner", "-i", str(raw), "-af", af, "-fps_mode", "cfr", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-g", "30",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", "-sn", str(dst)])
    poster_t = min(4.5, max(0.0, tl["duration"] / 2))
    run(["ffmpeg", "-y", "-hide_banner", "-ss", f"{poster_t:.2f}", "-i", str(dst), "-frames:v", "1", "-vf", "scale=1280:-2",
         "-q:v", "3", str(out / f"{uid}_poster.jpg")])
    srt, vtt = subtitles(tl["captions"])
    (out / f"{uid}.{SUB_SUFFIX}.srt").write_text(srt, encoding="utf-8")
    (out / f"{uid}.{SUB_SUFFIX}.vtt").write_text(vtt, encoding="utf-8")
    st = run(["ffmpeg", "-hide_banner", "-i", str(dst), "-af", "ebur128=peak=true", "-f", "null", "-"])
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", st)[-1]
    dur = lib.ffprobe_duration(dst)
    print(f"{dst.name}：时长 {dur:.1f}s（时间轴 {tl['duration']:.1f}s，差 {abs(dur - tl['duration']):.2f}s），响度 {loud} LUFS，"
          f"{dst.stat().st_size / 1e6:.1f} MB")
    return dst


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else None)
