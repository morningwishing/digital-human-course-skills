import json
import re

import pytest

import export_player
import lib
import player_fixture


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    d = tmp_path_factory.mktemp("dist")
    player_fixture.make(d)
    return d


def course_js(dist):
    s = (dist / "course.js").read_text(encoding="utf-8")
    m = re.match(r"^/\*.*?\*/\s*window\.COURSE = (.*);\s*$", s, re.S)
    assert m, "course.js 应为 window.COURSE = {...};"
    return json.loads(m.group(1))


def test_course_js_contract(dist):
    d = course_js(dist)
    assert set(d) == {"course", "lessons", "units", "questions", "stages", "outline", "contact", "featured"}   # featured：首页主推的样例课
    assert d["course"]["title"] == "外贸新人入门"
    u = d["units"]["T-1"]
    assert u["available"] and u["video"] == "media/T-1.mp4"
    assert {"modules", "anchors", "captions", "recap", "duration"} <= set(u)
    for c in u["captions"]:
        assert "lang" in c and "rb" not in c and "py" not in c
    assert any(c.get("hidden") for c in u["captions"]), "只听阶段的字幕要带 hidden"
    assert any(a["replay"] for a in u["anchors"])
    assert d["questions"]["T-1-q2"]["kind"] == "match" and len(d["questions"]["T-1-q2"]["pairs"]) == 3
    assert [l["units"] for l in d["lessons"]] == [["T-1"], ["T-2"]]


def test_dist_has_no_cdn(dist):
    bad = []
    for f in dist.rglob("*"):
        if f.suffix in (".html", ".js", ".css", ".txt"):
            s = f.read_text(encoding="utf-8")
            for m in re.finditer(r"(src|href)\s*=\s*[\"']https?://|url\(\s*[\"']?https?://|import\s+[^;]*https?://", s):
                bad.append(f"{f.name}: {m.group(0)}")
    assert not bad, bad


def test_dist_files(dist):
    for p in ("index.html", "course.js", "style.css", "app.js", "player.js", "quiz.js", "captions.js", "i18n.js",
              "store.js", "i18n/zh.js", "i18n/en.js", "media/T-1.mp4", "使用说明.txt"):
        assert (dist / p).exists(), p
    assert not list(dist.rglob("classroom*")) and not list(dist.rglob("practice*"))


def test_ui_packs_have_same_keys(dist):
    packs = {}
    for lg in ("zh", "en", "ja", "ko"):
        s = (dist / "i18n" / f"{lg}.js").read_text(encoding="utf-8")
        packs[lg] = json.loads(re.search(r"WM_I18N\.\w+ = (\{.*?\});\n", s, re.S).group(1))
    assert all(set(packs[lg]) == set(packs["zh"]) for lg in packs) and len(packs["zh"]) > 20


def test_split_long_en():
    en = "Thank you for your inquiry, we can offer two thousand square meters of tiles, and the price is valid for thirty days."
    caps = export_player.split_cap({"t0": 10.0, "t1": 20.0, "zh": "谢谢询盘。", "en": en, "lang": "en", "who": "lin"})
    assert len(caps) >= 2
    assert all(len(c["en"].split()) <= 14 for c in caps)
    assert " ".join(c["en"] for c in caps) == en
    assert caps[0]["t0"] == 10.0 and caps[-1]["t1"] == 20.0
    assert all(a["t1"] == b["t0"] for a, b in zip(caps, caps[1:]))
    assert all(c["zh"] == "谢谢询盘。" and c["who"] == "lin" for c in caps)


def test_short_and_zh_caps_untouched():
    c = {"t0": 0, "t1": 2, "zh": "FOB 是装船交货。", "en": "FOB means free on board.", "lang": "zh"}
    assert export_player.split_cap(c) == [c]


def test_export_refuses_video_timeline_mismatch(tmp_path):
    """重跑过 timeline 但没重新渲染：成片时长和时间轴对不上，导出必须报错（否则互动点、字幕全错位）。"""
    root = tmp_path / "root"
    player_fixture.make(tmp_path / "d1", root=root)
    tlp = root / "units" / "T-1" / "prod" / "timeline.json"
    tl = lib.read_json(tlp)
    tl["duration"] += 2.0
    lib.write_json(tlp, tl)
    with pytest.raises(ValueError, match="T-1"):
        export_player.main(root=root, dist=tmp_path / "d2", script=__import__("script_player"))


def test_split_long_en_without_punctuation_is_even():
    """没有标点可断的长句均分，不留孤词（15 词切成 8 + 7，而不是 14 + 1）。"""
    en = " ".join(f"w{k}" for k in range(15))
    caps = export_player.split_cap({"t0": 0.0, "t1": 15.0, "zh": "长句", "en": en, "lang": "en"})
    assert [len(c["en"].split()) for c in caps] == [8, 7]


def test_outline_defaults_to_produced_units(dist):
    """没有 data/outline.json 时，大纲就是已制作的课时，按课号排列、不分阶段。"""
    d = course_js(dist)
    assert d["stages"] == []
    assert [(o["n"], o["unit"]) for o in d["outline"]] == [(1, "T-1"), (2, "T-2")]
    assert all(o["stage"] is None for o in d["outline"])


def test_outline_with_upcoming_lessons_and_thumbs(tmp_path):
    """有大纲时：已制作的课链接到课时，没制作的标“即将上线”；有情景图才导出缩略图；讲师图与宋体一起导出。"""
    import subprocess
    root = player_fixture.ROOT
    player_fixture.make(tmp_path / "d0")
    sb = root / "shared" / "storyboard"
    sb.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180", "-frames:v", "1",
                    str(sb / "IMG-T-b.png")], check=True)
    lib.write_json(root / "data" / "outline.json", {
        "stages": [{"zh": "接住询盘", "en": "Inquiries"}, {"zh": "谈价", "en": "Deals"}],
        "intro": "大纲简介", "intro_en": "Outline intro",
        "lessons": [
            {"stage": 0, "unit": "T-1", "scene_img": "IMG-T-b", "scene": "场景一", "scene_en": "Scene 1", "gain": "学完一", "gain_en": "Gain 1"},
            {"stage": 0, "unit": "T-2", "scene": "场景二", "scene_en": "Scene 2"},
            {"stage": 1, "title": "客户嫌贵", "title_en": "Too expensive", "scene": "嫌贵", "scene_en": "Pricey", "quote": "Your price is high."}]})
    dist = tmp_path / "d1"
    import importlib, sys
    sys.modules.pop("script_player", None)
    s = importlib.import_module("script_player")
    d = export_player.main(root=root, dist=dist, script=s)
    assert [x["zh"] for x in d["stages"]] == ["接住询盘", "谈价"]
    o = d["outline"]
    assert [x["unit"] for x in o] == ["T-1", "T-2", None]
    assert o[0]["title"] == d["units"]["T-1"]["title"] and o[0]["gain"] == "学完一"
    assert o[0]["thumb"] == "img/scene-1.jpg" and (dist / "img" / "scene-1.jpg").exists()
    assert o[1]["thumb"] == "" and o[2]["title"] == "客户嫌贵" and o[2]["quote"] == "Your price is high."
    assert d["course"]["intro"] == "大纲简介"
    assert (dist / "img" / "teacher.png").exists() == export_player.TEACHER.exists(), "有讲师封面图才导出，没有就不带"
    assert (dist / "img" / "wechat_qr.png").exists() == export_player.WECHAT_QR.exists(), "有二维码才导出，没有就不带"
    assert (dist / "fonts" / "ui-serif-700.woff2").exists() and (dist / "fonts" / "ui-serif-400.woff2").exists()


def test_unit_extras_animated_video(tmp_path, monkeypatch):
    """课时附加内容（如“动画精讲”）：data/extras.json 登记的视频随课时导出，带封面和时长。"""
    import importlib, subprocess, sys
    root = player_fixture.ROOT
    player_fixture.make(tmp_path / "d0")
    vid = root / "animated" / "anim.mp4"
    vid.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=30:d=3", "-f", "lavfi",
                    "-i", "sine=d=3", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(vid)], check=True)
    lib.write_json(root / "data" / "extras.json", {"T-1": [{"src": "animated/anim.mp4", "poster_at": 1.0,
        "title": "动画精讲", "title_en": "Animated explainer", "desc": "一镜到底", "desc_en": "One shot"}]})
    sys.modules.pop("script_player", None)
    s = importlib.import_module("script_player")
    dist = tmp_path / "d1"
    d = export_player.main(root=root, dist=dist, script=s)
    ex = d["units"]["T-1"]["extras"]
    assert len(ex) == 1 and ex[0]["title"] == "动画精讲" and ex[0]["video"] == "media/T-1-x1.mp4"
    assert abs(ex[0]["duration"] - 3.0) < 0.2 and ex[0]["poster"] == "media/T-1-x1.jpg"
    assert (dist / "media" / "T-1-x1.mp4").exists() and (dist / "media" / "T-1-x1.jpg").exists()
    assert d["units"]["T-2"]["extras"] == []


def test_stale_wechat_qr_removed(tmp_path, monkeypatch):
    """二维码图片撤掉后重新导出：dist 里旧的二维码也要删掉，页面才会隐藏入口。"""
    dist = tmp_path / "d"
    (dist / "img").mkdir(parents=True)
    (dist / "img" / "wechat_qr.png").write_bytes(b"old")
    monkeypatch.setattr(export_player, "WECHAT_QR", tmp_path / "none.png")
    player_fixture.make(dist)
    assert not (dist / "img" / "wechat_qr.png").exists()
    assert course_js(dist)["contact"]["wechat_qr"] == ""


def test_stale_media_removed(tmp_path):
    """dist/media 里不再被课程引用的旧文件（撤掉的附加视频、测试残留）导出时删掉，旧版不留在交付物里。"""
    dist = tmp_path / "d"
    (dist / "media").mkdir(parents=True)
    for n in ("2-x1.mp4", "2-x1.jpg", "old.mp4"):
        (dist / "media" / n).write_bytes(b"old")
    player_fixture.make(dist)
    left = sorted(p.name for p in (dist / "media").iterdir())
    assert left == ["T-1.jpg", "T-1.mp4", "T-2.jpg", "T-2.mp4"], left
