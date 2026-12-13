import subprocess
from pathlib import Path

import pytest

import chanjing
import lib


def green_clip(path: Path, dur: float):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x00B140:s=320x240:r=25:d={dur}",
                    "-f", "lavfi", "-i", f"sine=d={dur}", "-vf", "drawbox=x=120:y=80:w=80:h=80:color=white:t=fill",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)


def tone(path: Path, dur: float):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=d={dur}", str(path)], check=True)


def pixel_rgba(webm: Path, x: int, y: int) -> bytes:
    r = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(webm), "-frames:v", "1",
                        "-vf", f"format=rgba,crop=1:1:{x}:{y}", "-f", "rawvideo", "-"], capture_output=True, check=True)
    return r.stdout[:4]


def test_ingest_alpha(tmp_path):
    raw, audio, out = tmp_path / "a.mp4", tmp_path / "a.wav", tmp_path / "a.webm"
    green_clip(raw, 2.0)
    tone(audio, 2.0)
    r = chanjing.ingest_one(raw, audio, out, mode="key")
    assert out.exists()
    assert pixel_rgba(out, 5, 5)[3] < 20          # 绿底被抠成透明
    assert pixel_rgba(out, 160, 120)[3] > 235      # 白块保留不透明
    assert r["bad_gaps"] == 0


def test_ingest_duration_mismatch(tmp_path):
    raw, audio = tmp_path / "AV-1-01.mp4", tmp_path / "AV-1-01.wav"
    green_clip(raw, 2.5)
    tone(audio, 2.0)
    with pytest.raises(ValueError) as e:
        chanjing.ingest_one(raw, audio, tmp_path / "x.webm")
    assert "AV-1-01" in str(e.value) and "0.5" in str(e.value)


def test_todo_lists_only_av(tmp_path):
    lib.write_json(tmp_path / "shared" / "clips" / "avatar_jobs.json", {"jobs": [
        {"stem": "AV-1-01", "unit": "1", "audio": "shared/audio/AV-1-01.mp3", "est": 15},
        {"stem": "AV-2-01", "unit": "2", "audio": "shared/audio/AV-2-01.mp3", "est": 15}]})
    md = chanjing.todo(unit="1", root=tmp_path).read_text(encoding="utf-8")
    assert "AV-1-01" in md and "AV-2-01" not in md
    assert "字幕" in md and "关闭" in md
    assert "shared/clips/raw/AV-1-01.mp4" in md


def test_ingest_crop_window(tmp_path):
    """默认模式：从 1920×1080 原片里裁出中间的竖版讲师画面。"""
    raw, audio, out = tmp_path / "c.mp4", tmp_path / "c.wav", tmp_path / "c.webm"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=1920x1080:r=25:d=2",
                    "-vf", "drawbox=x=656:y=0:w=608:h=1080:color=red:t=fill", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(raw)], check=True)
    tone(audio, 2.0)
    chanjing.ingest_one(raw, audio, out)
    wh = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                         "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout.strip()
    assert wh.strip(",") == "608,1080"
    px = pixel_rgba(out, 4, 540)
    assert px[0] > 180 and px[1] < 80          # 裁出来的是红色人像区，不含两侧灰边


def test_todo_crop_mode_settings(tmp_path):
    lib.write_json(tmp_path / "shared" / "clips" / "avatar_jobs.json", {"jobs": [
        {"stem": "AV-1-01", "unit": "1", "audio": "shared/audio/AV-1-01.mp3", "est": 15}]})
    md = chanjing.todo(unit="1", root=tmp_path).read_text(encoding="utf-8")
    assert "#00B140" not in md and "乐欣-专业" in md


def test_ingest_failed_qa_leaves_no_clip(tmp_path, monkeypatch):
    """帧检不过（跳帧 / 冻结）：不能留下 webm，否则时间轴照样采用坏片。"""
    lib.write_json(tmp_path / "shared" / "clips" / "avatar_jobs.json",
                   {"jobs": [{"stem": "AV-1-01", "unit": "1", "audio": "shared/audio/AV-1-01.mp3", "est": 2}]})
    (tmp_path / "shared" / "clips" / "raw").mkdir(parents=True)
    (tmp_path / "shared" / "clips" / "raw" / "AV-1-01.mp4").write_bytes(b"x")
    (tmp_path / "shared" / "audio").mkdir(parents=True)

    def fake_ingest_one(raw, audio, out, mode="crop"):
        out.write_bytes(b"webm")
        return {"frames": 60, "bad_gaps": 2, "dup_runs": [], "freeze_runs": []}
    monkeypatch.setattr(chanjing, "ingest_one", fake_ingest_one)
    with pytest.raises(SystemExit):
        chanjing.ingest("1", root=tmp_path)
    assert not (tmp_path / "shared" / "clips" / "AV-1-01.webm").exists()
