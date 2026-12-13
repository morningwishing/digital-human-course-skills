"""播放器测试夹具：用 fixtures/script_player.py 生成一套测试课程，视频用 ffmpeg 生成同时长的测试画面，再导出成离线播放器。

用法：python tests/player_fixture.py [dist 目录=player/dist]
不调用任何付费接口，也不跑 HyperFrames 渲染（播放器只关心视频时长和时间轴）。
课程根目录放在 work/player_fixture/（真实项目路径，含中文）。
"""
from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE / "fixtures")]
import build_data  # noqa: E402
import export_player  # noqa: E402
import lib  # noqa: E402
import timeline  # noqa: E402

ROOT = lib.ROOT / "work" / "player_fixture"
SENT = 1.6          # 每句假配音时长（秒）


def fake_audio(root: Path) -> None:
    """每个配音任务写一份 json（时长、逐句 spans）和一个空的 mp3 占位：timeline 只认文件在不在和 json 里的时长。"""
    for j in lib.read_json(root / "shared" / "audio" / "tts_jobs.json")["jobs"]:
        n = len(j["sentences"])
        spans = [[round(k * (SENT + 0.3), 3), round(k * (SENT + 0.3) + SENT, 3)] for k in range(n)]
        (root / "shared" / "audio" / f"{j['stem']}.mp3").write_bytes(b"")
        lib.write_json(root / "shared" / "audio" / f"{j['stem']}.json",
                       {"stem": j["stem"], "duration": spans[-1][1], "spans": spans})


def fake_video(out: Path, duration: float) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0E1A2B:s=640x360:r=30:d={duration:.3f}",
                    "-f", "lavfi", "-i", f"sine=f=330:d={duration:.3f}", "-af", "volume=0.2", "-shortest",
                    "-c:v", "libx264", "-preset", "ultrafast", "-g", "30", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-movflags", "+faststart", str(out)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-frames:v", "1", str(out.with_name(out.stem + "_poster.jpg"))],
                   check=True)


def make(dist: Path, root: Path = ROOT) -> dict:
    shutil.rmtree(root, ignore_errors=True)
    sys.modules.pop("script_player", None)
    s = importlib.import_module("script_player")
    build_data.build(s, root=root)
    fake_audio(root)
    for u in s.UNITS:
        uid = u.d["id"]
        tl = timeline.build(uid, root=root, dialogue_mod=s.DIALOGUE_MOD)
        fake_video(root / "units" / uid / "out" / f"{uid}.mp4", tl["duration"])
    return export_player.main(root=root, dist=dist, script=s)


if __name__ == "__main__":
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else lib.ROOT / "player" / "dist"
    make(d)
