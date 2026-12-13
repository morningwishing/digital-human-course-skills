import pytest

import lib
import timeline


def setup_unit(root, cues, audio):
    lib.write_json(root / "units" / "1" / "prod" / "cues.json", {
        "unit": "1", "title": "t", "title_en": "t", "lesson": 1, "recap": [], "gap": 0.45, "dialogue": None,
        "modules": [{"code": "m1", "title": "讲解", "title_en": "Lesson"}, {"code": "m3", "title": "对话", "title_en": "Dialogue"}],
        "cues": cues})
    for stem, (dur, spans) in audio.items():
        (root / "shared" / "audio").mkdir(parents=True, exist_ok=True)
        (root / "shared" / "audio" / f"{stem}.mp3").write_bytes(b"x")
        lib.write_json(root / "shared" / "audio" / f"{stem}.json", {"stem": stem, "duration": dur, "spans": spans})


BASE = [
    {"id": "1-01", "mod": "m1", "kind": "VO", "audio": ["VO-1-01"], "zh": ["甲。", "乙。"], "en": ["A.", "B."], "lang": "zh",
     "hold": 0, "est": 2},
    {"id": "1-02", "mod": "m1", "kind": "QZ", "audio": [], "est": 2.0, "questions": ["q1"], "replay": False, "lang": "zh"},
    {"id": "1-03", "mod": "m1", "kind": "VO", "audio": ["VO-1-03"], "zh": ["丙。"], "en": ["C."], "lang": "zh",
     "hold": 0.5, "est": 1},
]
AUDIO = {"VO-1-01": (2.0, [[0, 0.8], [1.2, 2.0]]), "VO-1-03": (1.0, [[0, 1.0]])}


def test_timeline_math(tmp_path):
    setup_unit(tmp_path, BASE, AUDIO)
    tl = timeline.build("1", root=tmp_path)
    c = tl["cues"]
    assert (c[0]["start"], c[0]["end"]) == (0.6, 3.05)
    assert (c[1]["start"], c[1]["end"]) == (3.05, 5.05)
    assert tl["anchors"][0]["pause"] == 3.85 and tl["anchors"][0]["time"] == 3.05
    assert c[2]["end"] == 7.0
    assert tl["duration"] == 8.2
    assert c[0]["spans"] == [[0.6, 1.4], [1.8, 2.6]]
    assert lib.read_json(tmp_path / "units" / "1" / "prod" / "timeline.json")["duration"] == 8.2


def test_captions_no_py_and_lang(tmp_path):
    setup_unit(tmp_path, BASE, AUDIO)
    caps = timeline.build("1", root=tmp_path)["captions"]
    assert [x["zh"] for x in caps] == ["甲。", "乙。", "丙。"]
    assert all("py" not in x and x["lang"] == "zh" for x in caps)


def test_missing_audio_exits(tmp_path):
    setup_unit(tmp_path, BASE, {"VO-1-01": AUDIO["VO-1-01"]})
    with pytest.raises(SystemExit):
        timeline.build("1", root=tmp_path)
    tl = timeline.build("1", root=tmp_path, allow_estimate=True)
    assert tl["estimated"] == ["VO-1-03"]


DLG = [
    {"id": "1-01", "mod": "m3", "kind": "CH", "audio": ["CH-1-D1"], "zh": ["你好。"], "en": ["Hello."], "lang": "en",
     "who": "lin", "phase": "listen", "hold": 0, "est": 1},
    {"id": "1-02", "mod": "m3", "kind": "QZ", "audio": [], "est": 2.0, "questions": ["q1"], "replay": True, "lang": "zh"},
]


def test_replay_uses_dialogue_mod(tmp_path):
    setup_unit(tmp_path, DLG, {"CH-1-D1": (1.0, [[0, 1.0]])})
    tl = timeline.build("1", root=tmp_path, dialogue_mod="m3")
    assert tl["anchors"][0]["replay"] == [0.6, 2.05]
    cap = tl["captions"][0]
    assert cap["en"] == "Hello." and cap["zh"] == "你好。" and cap["lang"] == "en" and cap["hidden"] is True
    tl = timeline.build("1", root=tmp_path, dialogue_mod="m9")
    assert tl["anchors"][0]["replay"] is None


def test_av_prefers_clip_duration(tmp_path, monkeypatch):
    cues = [{"id": "1-01", "mod": "m1", "kind": "AV", "audio": ["AV-1-01"], "zh": ["好。"], "en": ["OK."], "lang": "zh",
             "hold": 0, "est": 1}]
    setup_unit(tmp_path, cues, {"AV-1-01": (1.0, [[0, 1.0]])})
    (tmp_path / "shared" / "clips").mkdir(parents=True)
    (tmp_path / "shared" / "clips" / "AV-1-01.webm").write_bytes(b"x")
    monkeypatch.setattr(timeline.lib, "ffprobe_duration", lambda p: 1.08)
    c = timeline.build("1", root=tmp_path)["cues"][0]
    assert c["speech"] == 1.08 and c["asrc"] == "clip"
