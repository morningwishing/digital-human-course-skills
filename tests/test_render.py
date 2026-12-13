import importlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import build_comp
import build_data
import lib
import qa_frames
import render_segments
import timeline

FIX = Path(__file__).parent / "fixtures"


@pytest.mark.slow
def test_render_fixture_unit():
    root = lib.ROOT / "work" / "render_test"          # 真实项目路径（含中文）
    shutil.rmtree(root, ignore_errors=True)
    sys.path.insert(0, str(FIX))
    sys.modules.pop("script_render", None)
    s = importlib.import_module("script_render")
    sys.path.pop(0)
    build_data.build(s, root=root)
    for j in lib.read_json(root / "shared" / "audio" / "tts_jobs.json")["jobs"]:
        mp3 = root / "shared" / "audio" / f"{j['stem']}.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=330:d=2", "-af", "volume=0.3",
                        "-c:a", "libmp3lame", str(mp3)], check=True)
        lib.write_json(mp3.with_suffix(".json"), {"stem": j["stem"], "duration": 2.0, "spans": [[0, 2.0]]})
    tl = timeline.build("R-1", root=root, dialogue_mod="m3")
    build_comp.build("R-1", root=root, course=s.COURSE, cast=s.CAST)
    render_segments.main("R-1", root=root)
    out = root / "units" / "R-1" / "out" / "R-1.mp4"
    assert out.exists()
    assert abs(lib.ffprobe_duration(out) - tl["duration"]) < 0.1
    assert qa_frames.check(out)["bad_gaps"] == 0
    st = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128", "-f", "null", "-"],
                        capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", st)[-1])
    assert abs(loud + 16) <= 1.0, loud
    assert (root / "units" / "R-1" / "out" / "R-1.zh-en.vtt").exists()
    assert (root / "units" / "R-1" / "out" / "R-1_poster.jpg").exists()


def test_srt_skips_hidden(tmp_path):
    import finish
    caps = [{"t0": 0, "t1": 1, "zh": "甲", "en": "A"}, {"t0": 1, "t1": 2, "zh": "乙", "en": "B", "hidden": True}]
    srt, vtt = finish.subtitles(caps)
    assert "甲" in srt and "乙" not in srt and vtt.startswith("WEBVTT")


def test_render_forces_screenshot_capture(monkeypatch, tmp_path):
    """快速截帧（drawElement）会漏画对话回顾元素：分段渲染必须强制普通截图。"""
    calls = []

    class R:
        returncode, stdout, stderr = 0, "", ""

    def fake_sh(cmd, **kw):
        calls.append(cmd)
        (tmp_path / "renders" / "_m3.mp4").write_bytes(b"x")
        return R()
    monkeypatch.setattr(render_segments, "sh", fake_sh)
    monkeypatch.setattr(render_segments, "frames_of", lambda p: 10)
    render_segments.render_seg(tmp_path, {"code": "m3", "file": "segs/seg-m3.html", "f0": 0, "f1": 10}, tmp_path / "out.mp4")
    assert "--no-experimental-fast-capture" in calls[0]
    assert "screenshot" in render_segments.CAPTURE_TAG


def test_render_refuses_missing_assets(tmp_path, monkeypatch):
    """缺配图 / 讲师视频，或时间轴是估算值：不加 draft 直接拒绝渲染（避免把占位卡渲进正式成片）。"""
    prod = tmp_path / "units" / "X" / "prod"
    lib.write_json(prod / "comp" / "segments.json", {"segments": [], "missing": ["配图 IMG-1-a"]})
    lib.write_json(prod / "timeline.json", {"estimated": []})
    monkeypatch.setattr(render_segments, "render_seg", lambda *a, **k: pytest.fail("不应开始渲染"))
    with pytest.raises(SystemExit, match="IMG-1-a"):
        render_segments.main("X", root=tmp_path)
    lib.write_json(prod / "comp" / "segments.json", {"segments": [], "missing": []})
    lib.write_json(prod / "timeline.json", {"estimated": ["VO-1-02"]})
    with pytest.raises(SystemExit, match="估算"):
        render_segments.main("X", root=tmp_path)


def test_build_comp_lists_missing_assets(tmp_path):
    import importlib
    sys.path.insert(0, str(FIX))
    sys.modules.pop("script_comp", None)
    s = importlib.import_module("script_comp")
    sys.path.pop(0)
    build_data.build(s, root=tmp_path)
    for j in lib.read_json(tmp_path / "shared" / "audio" / "tts_jobs.json")["jobs"]:
        lib.write_json(tmp_path / "shared" / "audio" / f"{j['stem']}.json", {"duration": 1.5 * len(j["sentences"]),
                       "spans": [[1.5 * k, 1.5 * k + 1.2] for k in range(len(j["sentences"]))]})
        (tmp_path / "shared" / "audio" / f"{j['stem']}.mp3").write_bytes(b"x")
    timeline.build("C-1", root=tmp_path, dialogue_mod="m3")
    build_comp.build("C-1", root=tmp_path, course=s.COURSE)
    miss = lib.read_json(tmp_path / "units" / "C-1" / "prod" / "comp" / "segments.json")["missing"]
    assert any("IMG-C-a" in m for m in miss) and any("AV-C-1-01" in m for m in miss)
