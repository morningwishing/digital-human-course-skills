"""蝉镜手动流程：生成待办清单 → 用户在蝉镜网页上传配音、生成、下载 → 导入时核对时长、抠绿、帧级质检。

用法：
  python tools/chanjing.py todo [--unit U]     生成 review/蝉镜待办_<U>.md
  python tools/chanjing.py ingest [--unit U] [--key]
      shared/clips/raw/<stem>.mp4 → shared/clips/<stem>.webm
      默认 crop：从 1920×1080 原片裁出中间竖版讲师画面（公共形象自带背景，蝉镜没有抠像选项）；
      --key：绿幕抠像成透明背景（只适用于能换背景的形象，背景设为 #00B140）。
  python tools/chanjing.py ingest --jobs pip --unit U --pip
      全程讲师小窗：绿幕抠透明 + 裁出头肩方块（PIP_CROP），给右下角圆形头像用。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
import qa_frames  # noqa: E402

GREEN = "0x00B140"
CROP = (656, 0, 608, 1080)        # 公共形象在横版画面里的竖版人像区（x, y, w, h），按实测样片标定
MAX_DRIFT = 0.15
PIP_CROP = (722, 107, 480, 480)   # 圆形头像取景（x, y, w, h）：头顶上方留约 28 像素，2026-10-16 用户确认
FACE_BOX = (860, 140, 200, 220)   # 1920×1080 原片里讲师（乐欣-专业，开放平台生成）脸部的大致区域，用于冻结检查
SETTINGS = ["画面：横版 16:9", "数字人：乐欣-专业（开放平台公共形象，网页版无此形象时需改用接口 tools/chanjing_api.py），位置和缩放保持默认（居中）", "口型模型：高质版",
            "分辨率：1080P", "右侧「字幕」开关：**关闭**", "驱动方式：右上角「音频 → 上传音频」，上传下表里的 mp3"]


def _jobs(root: Path, unit: str | None, jobs: str = "avatar") -> list[dict]:
    jobs = lib.read_json(root / "shared" / "clips" / f"{jobs}_jobs.json")["jobs"]
    return [j for j in jobs if unit is None or j["unit"] == unit]


def todo(unit: str | None = None, root: Path = lib.ROOT) -> Path:
    rows = [f"| {j['stem']} | `{j['audio']}` | `shared/clips/raw/{j['stem']}.mp4` | 约 {j['est']:.0f} 秒 |"
            for j in _jobs(root, unit)]
    out = root / "review" / f"蝉镜待办_{unit or '全部'}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join([f"# 蝉镜待办 · 课时 {unit or '全部'}", "", "## 每段都按这个设置", "",
                              *[f"- {s}" for s in SETTINGS], "", "## 清单", "",
                              "| 段 | 上传这个配音 | 下载后保存为 | 时长 |", "|---|---|---|---|", *rows, "",
                              "全部下载好后运行：`python tools/chanjing.py ingest" + (f" --unit {unit}`" if unit else "`")])
                   + "\n", encoding="utf-8")
    return out


def ingest_one(raw: Path, audio: Path, out: Path, mode: str = "crop") -> dict:
    stem = Path(raw).stem
    dv, da = lib.ffprobe_duration(raw), lib.ffprobe_duration(audio)
    if abs(dv - da) > MAX_DRIFT:
        raise ValueError(f"{stem}：蝉镜视频 {dv:.2f} 秒，配音 {da:.2f} 秒，相差 {abs(dv - da):.2f} 秒，"
                         f"超过 {MAX_DRIFT} 秒。请检查是否上传错音频，或下载的不是这一段")
    out.parent.mkdir(parents=True, exist_ok=True)
    if mode == "key":
        vf, pix = f"chromakey={GREEN}:0.12:0.08,despill=type=green,format=yuva420p", "yuva420p"
    elif mode == "pip":
        x, y, w, h = PIP_CROP
        vf, pix = f"crop={w}:{h}:{x}:{y},chromakey={GREEN}:0.12:0.08,despill=type=green,format=yuva420p", "yuva420p"
    else:
        x, y, w, h = CROP
        vf, pix = f"crop={w}:{h}:{x}:{y}", "yuv420p"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-an", "-vf", vf, "-c:v", "libvpx-vp9",
                    "-pix_fmt", pix, "-b:v", "0", "-crf", "30", "-auto-alt-ref", "0", str(out)], check=True)
    w = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width",
                        "-of", "csv=p=0", str(raw)], capture_output=True, text=True, check=True).stdout.strip()
    box = FACE_BOX if w.strip(",") == "1920" else None
    return qa_frames.check(raw, face_box=box)


def ingest(unit: str | None = None, root: Path = lib.ROOT, mode: str = "crop", jobs: str = "avatar") -> None:
    missing, bad = [], []
    for j in _jobs(root, unit, jobs):
        raw = root / "shared" / "clips" / "raw" / f"{j['stem']}.mp4"
        if not raw.exists():
            missing.append(j["stem"])
            continue
        out = root / "shared" / "clips" / f"{j['stem']}.webm"
        r = ingest_one(raw, root / j["audio"], out, mode)
        ok = r["bad_gaps"] == 0 and not r["freeze_runs"]
        if not ok:                      # 帧检不过：删掉转出的片段，避免时间轴照样采用坏片
            out.unlink(missing_ok=True)
        bad += [] if ok else [j["stem"]]
        print(f"{'✓' if ok else '⚠'} {j['stem']}  跳帧 {r['bad_gaps']}  冻结 {r['freeze_runs']}")
    if missing:
        print("还没下载：" + "、".join(missing))
    if missing or bad:
        sys.exit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["todo", "ingest"])
    ap.add_argument("--unit")
    ap.add_argument("--key", action="store_true", help="绿幕抠像模式")
    ap.add_argument("--pip", action="store_true", help="全程讲师小窗：抠像 + 裁头肩")
    ap.add_argument("--jobs", default="avatar", choices=["avatar", "pip"])
    a = ap.parse_args()
    if a.cmd == "todo":
        print(todo(a.unit))
    else:
        ingest(a.unit, mode="pip" if a.pip else "key" if a.key else "crop", jobs=a.jobs)
