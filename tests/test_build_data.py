import importlib
import sys
from pathlib import Path

import pytest

import build_data
import lib

FIX = Path(__file__).parent / "fixtures"


def load_script(name="script_mini"):
    sys.path.insert(0, str(FIX))
    try:
        sys.modules.pop(name, None)
        return importlib.import_module(name)
    finally:
        sys.path.pop(0)


@pytest.fixture
def built(tmp_path):
    s = load_script()
    build_data.build(s, root=tmp_path)
    return tmp_path, s


def cues(root):
    return lib.read_json(root / "units" / "T-1" / "prod" / "cues.json")["cues"]


def test_cues_have_no_py(built):
    root, _ = built
    assert all("py" not in c for c in cues(root))


def test_dialogue_cues_lang_en(built):
    root, _ = built
    ch = [c for c in cues(root) if c["kind"] == "CH"]
    assert len(ch) == 2 and all(c["lang"] == "en" for c in ch)
    assert ch[0]["en"] == ["Could you quote FOB Shanghai?"] and ch[0]["zh"] == ["能报上海 FOB 价吗？"]
    assert all(c["lang"] == "zh" for c in cues(root) if c["kind"] in ("AV", "VO"))


def test_say_en_same_length(tmp_path):
    s = load_script()
    s.UNITS[0].vo(["一句。", "两句。"], ["Only one."], {"type": "callout"})
    with pytest.raises(ValueError) as e:
        build_data.build(s, root=tmp_path)
    assert "T-1-" in str(e.value)


def test_quiz_cue_est_2(built):
    root, _ = built
    qz = [c for c in cues(root) if c["kind"] == "QZ"]
    assert qz and all(c["est"] == 2.0 for c in qz)


def test_tts_jobs_one_per_audio_stem(built):
    root, _ = built
    jobs = lib.read_json(root / "shared" / "audio" / "tts_jobs.json")["jobs"]
    stems = [j["stem"] for j in jobs]
    assert len(stems) == len(set(stems))
    audio = {a for c in cues(root) for a in c.get("audio", [])}
    assert set(stems) == audio
    ch = next(j for j in jobs if j["stem"].startswith("CH-"))
    assert ch["voice"] == "carter" and ch["lang"] == "en"


def test_avatar_jobs_only_av(built):
    root, _ = built
    jobs = lib.read_json(root / "shared" / "clips" / "avatar_jobs.json")["jobs"]
    assert [j["stem"] for j in jobs] == ["AV-T-1-01"]
    assert jobs[0]["audio"] == "shared/audio/AV-T-1-01.mp3"


def test_quiz_must_match_questions(tmp_path):
    s = load_script()
    s.UNITS[0].quiz(["T-1-q9"])
    with pytest.raises(ValueError, match="T-1-q9"):
        build_data.build(s, root=tmp_path)


def test_unknown_image_rejected(tmp_path):
    s = load_script()
    s.UNITS[0].vo(["看图。"], ["Look."], {"type": "image"}, img=["IMG-nope"])
    with pytest.raises(ValueError, match="IMG-nope"):
        build_data.build(s, root=tmp_path)


def test_script_md_written(built):
    root, _ = built
    md = (root / "review" / "SCRIPT.md").read_text(encoding="utf-8")
    assert "报价入门" in md and "Could you quote FOB Shanghai?" in md
