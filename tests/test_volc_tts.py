import subprocess
from pathlib import Path

import pytest

import lib
import volc_tts


def sine(path: Path, dur: float):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=440:d={dur}", "-ar", "24000",
                    "-c:a", "libmp3lame", "-b:a", "64k", str(path)], check=True)


def test_assemble_spans(tmp_path):
    parts = []
    for i, d in enumerate([1.0, 0.5, 2.0]):
        p = tmp_path / f"s{i}.mp3"
        sine(p, d)
        parts.append(p)
    out = tmp_path / "out.mp3"
    spans = volc_tts.assemble(parts, 0.3, out)
    want = [[0, 1.0], [1.3, 1.8], [2.1, 4.1]]
    for (a, b), (x, y) in zip(spans, want):
        assert abs(a - x) < 0.04 and abs(b - y) < 0.04
    assert abs(lib.ffprobe_duration(out) - 4.1) < 0.06


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    lib.write_json(tmp_path / "shared" / "audio" / "tts_jobs.json", {
        "voices": {"teacher": {"voice_type": "v1", "speed": 1.0, "gap": 0.3}},
        "jobs": [{"stem": "VO-a", "voice": "teacher", "lang": "zh", "sentences": ["第一句。", "第二句。"], "unit": "1"},
                 {"stem": "VO-b", "voice": "teacher", "lang": "zh", "sentences": ["第三句。"], "unit": "2"}]})
    calls = []
    sample = tmp_path / "sample.mp3"
    sine(sample, 0.4)

    def fake(text, voice_type, speed):
        calls.append(text)
        return sample.read_bytes()

    monkeypatch.setattr(volc_tts, "synth_sentence", fake)
    return tmp_path, calls


def test_run_default_makes_no_request(jobs, capsys):
    """付费闸门：不加 go 只列清单，绝不发请求。"""
    root, calls = jobs
    volc_tts.run(root=root)
    assert calls == [] and "未加 --go" in capsys.readouterr().out


def test_run_writes_contract(jobs):
    root, calls = jobs
    volc_tts.run(root=root, go=True)
    j = lib.read_json(root / "shared" / "audio" / "VO-a.json")
    assert j["stem"] == "VO-a" and j["sentences"] == ["第一句。", "第二句。"] and len(j["spans"]) == 2
    assert abs(j["duration"] - 1.1) < 0.08
    assert (root / "shared" / "audio" / "VO-a.mp3").exists()


def test_run_skips_existing(jobs):
    root, calls = jobs
    volc_tts.run(root=root, go=True)
    n = len(calls)
    volc_tts.run(root=root, go=True)
    assert len(calls) == n
    volc_tts.run(root=root, force=True, go=True)
    assert len(calls) == n                                  # 逐句缓存：重做整段也不重复付费


def test_run_unit_filter(jobs):
    root, calls = jobs
    volc_tts.run(root=root, unit="2", go=True)
    assert calls == ["第三句。"]


def test_dry_makes_no_request(jobs, capsys):
    root, calls = jobs
    volc_tts.run(root=root)
    assert calls == []
    out = capsys.readouterr().out
    assert "3 句" in out and "12 字" in out


def test_error_hides_key(monkeypatch):
    monkeypatch.setattr(volc_tts.lib, "env", lambda k: "secretkey0000abcd" if k == "VOLC_API_KEY" else "seed-tts-x")

    class R:
        status_code = 401
        text = "unauthorized key=secretkey0000abcd"

        def iter_lines(self):
            return iter([])

    monkeypatch.setattr(volc_tts.requests, "post", lambda *a, **k: R())
    with pytest.raises(RuntimeError) as e:
        volc_tts.synth_sentence("你好", "v1", 1.0)
    assert "secretkey0000abcd" not in str(e.value) and "abcd" not in str(e.value) and "***" in str(e.value)


def test_parse_chunked_response():
    import base64
    a, b = base64.b64encode(b"AAA").decode(), base64.b64encode(b"BBB").decode()
    lines = [f'{{"code":0,"data":"{a}"}}', f'{{"code":0,"data":"{b}"}}', '{"code":20000000,"message":"ok","data":null}']
    assert volc_tts.parse_audio(lines) == b"AAABBB"


def test_audition_candidates_and_duplicates(tmp_path, monkeypatch):
    """每个角色可试听多个候选音色；音频完全相同的候选（音色不存在被换成默认声音）要标出来。"""
    audio = {"a": b"AAA", "b": b"BBB", "c": b"AAA", "d": b"DDD"}
    monkeypatch.setattr(volc_tts, "synth_sentence", lambda text, v, speed: audio[v])
    dup = volc_tts.audition(root=tmp_path, candidates={"teacher": ["a", "b", "c"], "carter": ["d"]})
    out = tmp_path / "review" / "试听"
    assert sorted(p.name for p in out.glob("*.mp3")) == ["carter_d.mp3", "teacher_a.mp3", "teacher_b.mp3", "teacher_c.mp3"]
    assert dup == {"teacher_c": "teacher_a"}


def test_failed_run_reuses_finished_sentences(jobs, monkeypatch):
    """一段里第 2 句失败：重跑时第 1 句不再付费。"""
    root, calls = jobs
    ok = volc_tts.synth_sentence
    state = {"fail": True}

    def flaky(text, voice_type, speed):
        if text == "第二句。" and state["fail"]:
            raise RuntimeError("网络中断")
        return ok(text, voice_type, speed)
    monkeypatch.setattr(volc_tts, "synth_sentence", flaky)
    with pytest.raises(RuntimeError):
        volc_tts.run(root=root, unit="1", go=True)
    state["fail"] = False
    volc_tts.run(root=root, unit="1", go=True)
    assert calls == ["第一句。", "第二句。"]


def test_script_change_triggers_resynthesis(jobs):
    """讲稿改了句子：只看 json 是否存在会漏配，必须比对句子 / 音色。"""
    root, calls = jobs
    volc_tts.run(root=root, go=True)
    jf = root / "shared" / "audio" / "tts_jobs.json"
    d = lib.read_json(jf)
    d["jobs"][1]["sentences"] = ["第三句改了。"]
    lib.write_json(jf, d)
    volc_tts.run(root=root, go=True)
    assert calls[-1] == "第三句改了。"
    assert lib.read_json(root / "shared" / "audio" / "VO-b.json")["sentences"] == ["第三句改了。"]


def test_parse_audio_requires_end_marker():
    """数据流中途被截断（没有收到 20000000 结束标记）：不能静默收下残缺音频。"""
    import base64
    a = base64.b64encode(b"AAA").decode()
    with pytest.raises(RuntimeError, match="截断"):
        volc_tts.parse_audio([f'{{"code":0,"data":"{a}"}}'])
    assert volc_tts.parse_audio([f'{{"code":0,"data":"{a}"}}', '{"code":20000000,"message":"ok"}']) == b"AAA"
