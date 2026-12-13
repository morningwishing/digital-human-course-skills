"""帧级质检：时间戳跳帧、连续重复帧、嘴部（或全画面）冻结。

用法：python tools/qa_frames.py <视频> [x y w h]
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

FREEZE_YDIF = 0.3       # 区域平均亮度变化低于它算"没动"
FREEZE_MIN = 10         # 连续这么多帧没动算冻结
DUP_MIN = 3             # 连续这么多帧被判重复算一段


def _fps(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=r_frame_rate",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    a, b = r.split("/")
    return float(a) / float(b)


def _pts(path: Path) -> list[float]:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=pts_time",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    return [float(x.strip(",")) for x in r.split() if x.strip(",")]


def _runs(flags: list[bool], min_len: int) -> list[tuple[int, int]]:
    out, start = [], None
    for i, f in enumerate(flags + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if i - start >= min_len:
                out.append((start, i))
            start = None
    return out


def check(path: Path, face_box: tuple[int, int, int, int] | None = None,
          speech: list[list[float]] | None = None) -> dict:
    """返回 {frames, bad_gaps, dup_runs, freeze_runs}；run 为 [起秒, 止秒]。speech 给出时只在讲话区间统计冻结。"""
    path = Path(path)
    fps, pts = _fps(path), _pts(path)
    step = 1 / fps
    bad_gaps = sum(1 for a, b in zip(pts, pts[1:]) if abs((b - a) - step) > 0.001)

    crop = f"crop={face_box[2]}:{face_box[3]}:{face_box[0]}:{face_box[1]}," if face_box else ""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf",
                        f"{crop}signalstats,metadata=print:key=lavfi.signalstats.YDIF", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    ydif = [float(x) for x in re.findall(r"YDIF=([\d.]+)", r.stderr)]

    def in_speech(i: int) -> bool:
        return speech is None or any(a <= i * step <= b for a, b in speech)

    still = [i > 0 and v < FREEZE_YDIF and in_speech(i) for i, v in enumerate(ydif)]
    freeze_runs = [[round(a * step, 2), round(b * step, 2)] for a, b in _runs(still, FREEZE_MIN)]

    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", f"{crop}mpdecimate", "-loglevel", "debug",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    drops = [l for l in r.stderr.splitlines() if "mpdecimate" in l and (" drop " in l or " keep " in l)]
    dropped = [" drop " in l for l in drops]
    dup_runs = [[round(a * step, 2), round(b * step, 2)] for a, b in _runs(dropped, DUP_MIN)]
    if speech is not None:
        dup_runs = [x for x in dup_runs if any(a <= x[0] <= b for a, b in speech)]
    return {"frames": len(pts), "bad_gaps": bad_gaps, "dup_runs": dup_runs, "freeze_runs": freeze_runs}


if __name__ == "__main__":
    box = tuple(int(x) for x in sys.argv[2:6]) if len(sys.argv) >= 6 else None
    print(check(Path(sys.argv[1]), box))
