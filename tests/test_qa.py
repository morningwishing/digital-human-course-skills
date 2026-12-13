import os
import subprocess
from pathlib import Path

import pytest

import lib
import qa_asr
import qa_frames

SAMPLE_B = Path(os.environ.get("COURSE_QA_SAMPLE_MP4", "__missing_optional_sample__.mp4"))


def test_check_terms():
    assert qa_asr.check_terms("报价 F O B 上海", ["FOB", "CIF"]) == {"FOB": True, "CIF": False}


def test_check_terms_slash():
    assert qa_asr.check_terms("pay by T T in advance", ["T/T", "L/C"]) == {"T/T": True, "L/C": False}


def test_terms_in():
    assert qa_asr.terms_in("我们讲 EXW、FOB 和信用证 L/C。") == ["EXW", "FOB", "L/C"]


def test_score_zh():
    assert abs(qa_asr.score("大家好", "大家号", "zh") - 1 / 3) < 1e-6


def test_score_zh_ignores_punct():
    assert qa_asr.score("大家好，欢迎。", "大家好欢迎", "zh") == 0


def test_score_en_numbers():
    ref = "For example, six hundred eighty US dollars per ton."
    hyp = "For example 680 US dollars per ton"
    assert qa_asr.score(ref, hyp, "en") == 0


def test_report_flags(tmp_path, monkeypatch):
    lib.write_json(tmp_path / "units" / "1" / "prod" / "cues.json", {"cues": [
        {"id": "1-01", "kind": "VO", "audio": ["VO-1-01"], "lang": "zh", "zh": ["报价 FOB 上海。"], "en": ["x"]},
        {"id": "1-02", "kind": "CH", "audio": ["CH-1-D1"], "lang": "en", "zh": ["x"], "en": ["Hello there."]},
        {"id": "1-03", "kind": "QZ", "audio": [], "lang": "zh"}]})
    for s in ("VO-1-01", "CH-1-D1"):
        (tmp_path / "shared" / "audio").mkdir(parents=True, exist_ok=True)
        (tmp_path / "shared" / "audio" / f"{s}.mp3").write_bytes(b"x")
    hyp = {"VO-1-01.mp3": "报价佛布上海", "CH-1-D1.mp3": "Hello there."}
    monkeypatch.setattr(qa_asr, "transcribe", lambda p, lang: [{"start": 0, "end": 1, "text": hyp[Path(p).name]}])
    md = qa_asr.report("1", root=tmp_path).read_text(encoding="utf-8")
    line_vo = next(l for l in md.splitlines() if "1-01" in l)
    line_ch = next(l for l in md.splitlines() if "1-02" in l)
    assert "⚠" in line_vo and "FOB" in line_vo
    assert "⚠" not in line_ch


def _make_video(path: Path, freeze=None):
    vf = "format=yuv420p"
    if freeze:
        a, b = freeze
        vf = f"split[x][y];[x][y]freezeframes=first={a}:last={b}:replace={a}," + vf
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=3",
                    "-vf", vf, "-c:v", "libx264", str(path)], check=True)


def test_frames_detects_freeze(tmp_path):
    p = tmp_path / "f.mp4"
    _make_video(p, freeze=(30, 48))
    r = qa_frames.check(p)
    assert r["frames"] == 90
    assert r["bad_gaps"] == 0
    assert len(r["freeze_runs"]) == 1
    a, b = r["freeze_runs"][0]
    assert abs(a - 1.0) < 0.1 and abs(b - 1.6) < 0.1


def test_frames_clean_synthetic(tmp_path):
    p = tmp_path / "ok.mp4"
    _make_video(p)
    r = qa_frames.check(p)
    assert r["bad_gaps"] == 0 and r["freeze_runs"] == [] and r["dup_runs"] == []


@pytest.mark.skipif(not SAMPLE_B.exists(), reason="实测样片不在")
def test_frames_clean_on_real_sample():
    r = qa_frames.check(SAMPLE_B, face_box=(810, 330, 300, 200))
    assert r["bad_gaps"] == 0 and r["freeze_runs"] == []


def test_score_en_spelling_variants():
    """同音人名、英美拼法不算读错：Whisper 把 Lin 写成 Lynn、grey 写成 gray。"""
    assert qa_asr.score("Hi Lin, thanks for the quick reply.", "Hi Lynn, thanks for the quick reply.", "en") == 0
    assert qa_asr.score("That's right. Polished, in light grey.", "That's right, polished in light gray.", "en") == 0
    assert qa_asr.score("Hi Lin.", "Hi Tom.", "en") > 0


def test_score_en_slash_abbr_and_proforma():
    """T/T 写成 TT、L/C 写成 LC、proforma 写成 pro forma 都不算读错。"""
    assert qa_asr.score("we need a 30% deposit by T/T.", "we need a 30% deposit by TT.", "en") == 0
    assert qa_asr.score("An L/C costs us more.", "An LC costs us more.", "en") == 0
    assert qa_asr.score("the proforma invoice", "the pro forma invoice", "en") == 0
    assert qa_asr.score("by T/T", "by DD", "en") > 0


def test_check_terms_word_boundary():
    """不能在普通单词里“找到”术语：shipping 里的 pi、specific 里的 cif、letter 里的 t t 都不算。"""
    assert qa_asr.check_terms("the shipping is specific, a letter", ["PI", "CIF", "T/T"]) == {"PI": False, "CIF": False, "T/T": False}
    assert qa_asr.check_terms("报价FOB上海，付款用TT，开 L C", ["FOB", "T/T", "L/C"]) == {"FOB": True, "T/T": True, "L/C": True}
    assert qa_asr.check_terms("we can send the P.I. today", ["PI"]) == {"PI": True}


def test_check_terms_consecutive_spelled_terms():
    """讲师连着逐字母读“E X W F O B 和 C I F”：字母串里的每个术语都算读出。"""
    assert qa_asr.check_terms("三个词。 E X W F O B 和 C I F", ["EXW", "FOB", "CIF"]) == {"EXW": True, "FOB": True, "CIF": True}
    assert qa_asr.check_terms("the shipping is specific", ["PI", "CIF"]) == {"PI": False, "CIF": False}
