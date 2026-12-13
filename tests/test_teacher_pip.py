"""全程讲师小窗：讲师连续讲话片段分组、按时间轴原位拼配音、任务清单、抠像裁头肩。"""
import subprocess

import chanjing
import chanjing_api
import lib
import teacher_pip


def cue(cid, kind, start, speech, audio=None):
    return {"id": cid, "kind": kind, "start": start, "end": start + speech + 0.45, "speech": speech,
            "audio": [audio] if audio else []}


UNIT = {"unit": "1", "cues": [
    cue("1-01", "AV", 0.6, 2.0, "AV-1-01"),
    cue("1-02", "VO", 3.05, 1.5, "VO-1-02"),
    cue("1-03", "QZ", 5.0, 2.0),                   # 答题定格：讲师不说话，但不打断连续段
    cue("1-04", "VO", 7.0, 1.0, "VO-1-04"),
    cue("1-05", "CH", 8.45, 1.0, "CH-1-D1"),       # 对话角色说话：讲师段到此为止
    cue("1-06", "VO", 9.9, 1.2, "VO-1-06"),
    cue("1-07", "AV", 11.55, 2.0, "AV-1-07")]}


def test_runs_group_teacher_speech_and_break_on_dialogue():
    rs = teacher_pip.runs(UNIT)
    assert [r["stem"] for r in rs] == ["PIP-1-a", "PIP-1-b"]
    a, b = rs
    assert [i["audio"] for i in a["items"]] == ["AV-1-01", "VO-1-02", "VO-1-04"]
    assert a["start"] == 0.6 and a["end"] == 8.0
    assert [i["audio"] for i in b["items"]] == ["VO-1-06", "AV-1-07"]
    assert b["start"] == 9.9 and round(b["end"], 3) == 13.55


def tone(path, dur, freq=440):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}", str(path)], check=True)


def loud(path, t0, t1) -> float:
    r = subprocess.run(["ffmpeg", "-v", "info", "-ss", str(t0), "-t", str(t1 - t0), "-i", str(path),
                        "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    return float(r.stderr.split("mean_volume:")[1].split("dB")[0])


def test_prep_mixes_audio_in_place_and_writes_jobs(tmp_path):
    au = tmp_path / "shared" / "audio"
    au.mkdir(parents=True)
    for s in ("AV-1-01", "VO-1-02", "VO-1-04", "VO-1-06", "AV-1-07"):
        tone(au / f"{s}.mp3", 1.0)
    u = {"unit": "1", "cues": [cue("1-01", "AV", 0.6, 1.0, "AV-1-01"), cue("1-02", "VO", 3.0, 1.0, "VO-1-02")]}
    jobs = teacher_pip.prep(u, root=tmp_path)
    assert [j["stem"] for j in jobs] == ["PIP-1-a"]
    out = tmp_path / "shared" / "audio" / "PIP-1-a.mp3"
    assert abs(lib.ffprobe_duration(out) - 3.4) < 0.08          # 0.6 → 4.0
    assert loud(out, 0.1, 0.9) > -40                           # 第一句在开头
    assert loud(out, 1.3, 2.2) < -60                           # 两句之间是静音
    assert loud(out, 2.5, 3.3) > -40                           # 第二句在 3.0 - 0.6 = 2.4 秒处
    saved = lib.read_json(tmp_path / "shared" / "clips" / "pip_jobs.json")["jobs"]
    assert saved[0]["audio"] == "shared/audio/PIP-1-a.mp3" and saved[0]["start"] == 0.6 and saved[0]["end"] == 4.0


def test_prep_keeps_other_units(tmp_path):
    lib.write_json(tmp_path / "shared" / "clips" / "pip_jobs.json",
                   {"jobs": [{"stem": "PIP-2-a", "unit": "2", "audio": "x", "est": 1, "start": 0, "end": 1}]})
    (tmp_path / "shared" / "audio").mkdir(parents=True)
    tone(tmp_path / "shared" / "audio" / "AV-1-01.mp3", 1.0)
    teacher_pip.prep({"unit": "1", "cues": [cue("1-01", "AV", 0.6, 1.0, "AV-1-01")]}, root=tmp_path)
    stems = [j["stem"] for j in lib.read_json(tmp_path / "shared" / "clips" / "pip_jobs.json")["jobs"]]
    assert stems == ["PIP-2-a", "PIP-1-a"]


def test_chanjing_plan_reads_pip_jobs(tmp_path):
    (tmp_path / "shared" / "audio").mkdir(parents=True)
    tone(tmp_path / "shared" / "audio" / "PIP-1-a.mp3", 2.0)
    lib.write_json(tmp_path / "shared" / "clips" / "pip_jobs.json", {"jobs": [
        {"stem": "PIP-1-a", "unit": "1", "audio": "shared/audio/PIP-1-a.mp3", "est": 2.0, "start": 0.6, "end": 2.6}]})
    todo = chanjing_api.plan(tmp_path, unit="1", jobs="pip")
    assert [j["stem"] for j in todo] == ["PIP-1-a"]


def test_ingest_pip_keys_and_crops_head_square(tmp_path):
    """pip 模式：绿幕抠透明 + 从 1920×1080 原片裁出头肩方块。"""
    raw, audio, out = tmp_path / "p.mp4", tmp_path / "p.wav", tmp_path / "p.webm"
    x, y, w, h = chanjing.PIP_CROP
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x00B140:s=1920x1080:r=25:d=2",
                    "-f", "lavfi", "-i", "sine=d=2", "-vf",
                    f"drawbox=x={x + w // 2 - 50}:y={y + 40}:w=100:h=100:color=white:t=fill",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(raw)], check=True)
    tone(audio, 2.0)
    chanjing.ingest_one(raw, audio, out, mode="pip")
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                           "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout.strip()
    assert size == f"{w},{h}"

    def px(px_x, px_y):
        r = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(out), "-frames:v", "1",
                            "-vf", f"format=rgba,crop=1:1:{px_x}:{px_y}", "-f", "rawvideo", "-"],
                           capture_output=True, check=True)
        return r.stdout[:4]
    assert px(5, 5)[3] < 20                     # 绿底透明
    assert px(w // 2, 90)[3] > 235              # 白块（头部位置）保留
