import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import build_comp
import build_data
import lib
import timeline

FIX = Path(__file__).parent / "fixtures"


def make_unit(root: Path) -> dict:
    sys.path.insert(0, str(FIX))
    sys.modules.pop("script_comp", None)
    s = importlib.import_module("script_comp")
    sys.path.pop(0)
    build_data.build(s, root=root)
    for j in lib.read_json(root / "shared" / "audio" / "tts_jobs.json")["jobs"]:
        n = len(j["sentences"])
        lib.write_json(root / "shared" / "audio" / f"{j['stem']}.json",
                       {"stem": j["stem"], "duration": 1.5 * n, "spans": [[1.5 * k, 1.5 * k + 1.2] for k in range(n)]})
        (root / "shared" / "audio" / f"{j['stem']}.mp3").write_bytes(b"x")
    timeline.build("C-1", root=root, dialogue_mod="m3")
    return s.COURSE


@pytest.fixture(scope="module")
def comp(tmp_path_factory):
    root = tmp_path_factory.mktemp("comp")
    course = make_unit(root)
    build_comp.build("C-1", root=root, course=course)
    return root / "units" / "C-1" / "prod" / "comp", root


def test_comp_builds_for_fixture(comp):
    c, root = comp
    tl = lib.read_json(root / "units" / "C-1" / "prod" / "timeline.json")
    seg = lib.read_json(c / "segments.json")
    assert [s["code"] for s in seg["segments"]] == ["m0", "m1", "m3", "m9"]
    for s in seg["segments"]:
        assert (c / s["file"]).exists() and (c / "compositions" / f"mod-{s['code']}.html").exists()
    assert seg["frames"] == round(tl["duration"] * 30)
    assert (c / "index.html").exists() and (c / "assets" / "vendor" / "gsap.min.js").exists()


def test_comp_renders_all_layouts(comp):
    c, _ = comp
    m1 = (c / "compositions" / "mod-m1.html").read_text(encoding="utf-8")
    for marker in ('class="term', 'class="inquiry', 'class="flow', 'class="compare', 'class="callout'):
        assert marker in m1, marker
    assert "待生成" in m1                       # 缺配图时显示占位面板
    m3 = (c / "compositions" / "mod-m3.html").read_text(encoding="utf-8")
    assert "Could you quote FOB?" in m3        # 回顾阶段显示英文原句
    assert 'class="quizhold' in m1


def test_comp_no_ruby_no_cdn(comp):
    c, _ = comp
    for p in [c / "index.html", *c.glob("seg-*.html"), *(c / "compositions").glob("*.html")]:
        t = p.read_text(encoding="utf-8")
        assert "<ruby" not in t and "cdn.jsdelivr" not in t and "https://" not in t, p.name


def test_footer_replaces_top_left_tabs(comp):
    """方案 B：去掉左上角“课程名 + 胶囊导航”（与公司课程雷同），改为底部页脚 + 4 段进度条；纸面底色。"""
    c, root = comp
    t = (c / "index.html").read_text(encoding="utf-8")
    assert 'id="hud"' not in t and 'class="tab"' not in t and 'id="grid"' not in t
    assert 'id="foot"' in t and "外贸新人入门" in t and "L02" in t and "报价与贸易术语" in t
    assert t.count('class="fbar"') == 4
    expected_bg = build_comp.brand(root).get("bg", "#F6F4EF")
    assert expected_bg in t
    foot = t[t.index('id="foot"'):t.index('class="fr"')]
    assert "示范品牌" in foot and foot.index("示范品牌") < foot.index("外贸新人入门")   # 页脚左侧：品牌 · 课程名 · 课时
    seg = (c / "segs" / "seg-m1.html").read_text(encoding="utf-8")
    assert "示范品牌" in seg[seg.index('id="foot"'):]


def test_avatar_placeholder_without_clip(comp):
    c, _ = comp
    m0 = (c / "compositions" / "mod-m0.html").read_text(encoding="utf-8")
    assert "讲师视频待生成" in m0


@pytest.mark.slow
def test_comp_hyperframes_check():
    """在真实项目路径（含中文）下构建并跑 hyperframes check。"""
    root = lib.ROOT / "work" / "comp_test"
    shutil.rmtree(root, ignore_errors=True)
    course = make_unit(root)
    build_comp.build("C-1", root=root, course=course)
    c = root / "units" / "C-1" / "prod" / "comp"
    r = subprocess.run([shutil.which("npx"), "--yes", f"hyperframes@{build_comp.HF_VERSION}", "check"], cwd=c,
                       capture_output=True, text=True, encoding="utf-8", errors="ignore", env=build_comp.npx_env())
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


def test_single_root_entry(comp):
    c, _ = comp
    assert [p.name for p in c.glob("*.html")] == ["index.html"]
    seg = lib.read_json(c / "segments.json")["segments"][0]
    t = (c / seg["file"]).read_text(encoding="utf-8")
    assert seg["file"].startswith("segs/") and '<base href="../">' in t


def test_fonts_are_subset(comp):
    c, _ = comp
    fonts = list((c / "assets" / "fonts").iterdir())
    assert fonts and all(f.suffix == ".woff2" and f.stat().st_size < 2_000_000 for f in fonts), \
        [(f.name, f.stat().st_size) for f in fonts]


def test_bubble_height_grows_with_long_lines():
    """长句折行后气泡要变高，不能写死 148 像素（样片里小林的长句被下一条气泡盖住）。"""
    short = build_comp.bubble_height("Hi Lin, thanks for the quick reply.", "你好小林，谢谢你这么快回复。")
    long = build_comp.bubble_height("My pleasure, Mr. Carter. Just to confirm, you need 2,000 square meters of 600 by 600 tiles?",
                                    "不客气，卡特先生。跟您确认一下，您需要两千平方米、六百乘六百的瓷砖，对吗？")
    assert short >= 120 and long > short + 60


def test_chat_shift_keeps_newest_bubble_visible():
    hs = [150, 260, 150, 150, 150, 150]
    shifts = build_comp.chat_shifts(hs, view=620, gap=22)
    tops = [sum(hs[:k]) + 22 * k for k in range(len(hs))]
    for k, s in enumerate(shifts):
        assert tops[k] + hs[k] - s <= 620                 # 第 k 条完整露出
        assert s >= 0 and (k == 0 or s >= shifts[k - 1])   # 只往上移，不回跳
    assert shifts[0] == 0 and shifts[-1] > 0


def test_section_dividers_from_second_module(comp):
    c, _ = comp
    assert 'class="divider' not in (c / "compositions" / "mod-m0.html").read_text(encoding="utf-8")
    for code, num in (("m1", "02"), ("m3", "03"), ("m9", "04")):
        t = (c / "compositions" / f"mod-{code}.html").read_text(encoding="utf-8")
        assert 'class="divider' in t and f">{num}<" in t, code


def test_checkpoint_numbering(comp):
    c, _ = comp
    m1 = (c / "compositions" / "mod-m1.html").read_text(encoding="utf-8")
    m3 = (c / "compositions" / "mod-m3.html").read_text(encoding="utf-8")
    assert "CHECKPOINT 1 / 2" in m1 and "CHECKPOINT 2 / 2" in m3
    assert "答题时间" not in m1 + m3 and "请作答" not in m1 + m3


def test_review_is_minutes_not_bubbles(comp):
    c, _ = comp
    m3 = (c / "compositions" / "mod-m3.html").read_text(encoding="utf-8")
    assert 'class="mins' in m3 and 'class="bubble' not in m3 and 'class="ln' in m3


def test_recap_is_action_checklist_with_nameplate(comp):
    c, _ = comp
    m9 = (c / "compositions" / "mod-m9.html").read_text(encoding="utf-8")
    assert 'class="ck' in m9 and "FOB：装船交货" in m9 and "Action Checklist" in m9
    m0 = (c / "compositions" / "mod-m0.html").read_text(encoding="utf-8")
    assert 'class="np"' in m0 or "讲师视频待生成" in m0


def test_next_lesson_bar(tmp_path):
    lib.write_json(tmp_path / "units" / "X-2" / "prod" / "cues.json", {"lesson": 3, "title": "付款方式", "title_en": "Payment"})
    lib.write_json(tmp_path / "units" / "X-1" / "prod" / "cues.json", {"lesson": 2, "title": "报价", "title_en": "Quote"})
    assert build_comp.next_lesson(tmp_path, 2) == {"lesson": 3, "title": "付款方式", "title_en": "Payment"}
    assert build_comp.next_lesson(tmp_path, 3) is None


def test_minutes_rows_auto_height_and_conservative_estimate():
    """纪要行不写死高度（长句自然撑开，不会压到下一条）；滚动估算按每行 38 个字符，宁可多滚一点。"""
    en = "We would like delivery to Hamburg in May, packed on wooden pallets."   # 66 字符：按 42 估 2 行，按 38 估 2 行
    en3 = "We would like the delivery to Hamburg in May, packed on wooden pallets please."  # 按 42 估 2 行，按 38 估 3 行
    assert build_comp._wrap(en3, 42) == 2 and build_comp._wrap(en3, 38) == 3
    assert build_comp.bubble_height(en3, "好") == 44 + 3 * 45 + 4 + 34
    assert build_comp.bubble_height(en, "好") == 44 + 2 * 45 + 4 + 34


def test_minutes_html_has_no_fixed_row_height(comp):
    c, _ = comp
    m3 = (c / "compositions" / "mod-m3.html").read_text(encoding="utf-8")
    import re
    rows = re.findall(r'<div class="ln[^"]*" id="[^"]+"[^>]*>', m3)
    assert rows and all("height:" not in r for r in rows), rows[:2]


def test_inquiry_repeated_mark_ids_unique(tmp_path):
    """同一个高亮短语在两行里都出现：元素 id 不能重复。"""
    import re
    cx = build_comp.Ctx({"_brand": {}, "cues": []}, {"start": 0, "code": "m1"}, tmp_path, {}, {})
    c = {"id": "1-03", "start": 0.0, "end": 5.0, "speech": 4.0, "spans": [[0, 2], [2, 4]],
         "layout": {"type": "inquiry", "sender": "A", "subject": "B", "body": ["Need 2,000 sqm.", "Confirm 2,000 sqm?"],
                    "mark": ["2,000 sqm"]}}
    build_comp.R_inquiry(cx, c)
    ids = re.findall(r'id="([^"]+)"', "".join(cx.html))
    assert len(ids) == len(set(ids)), ids
    assert "".join(cx.html).count("<mark") == 2


def test_font_subset_covers_course_brand(comp):
    """页脚里的品牌名、课程名也要进字体子集，否则渲染时退回系统字体（“木舟AI”曾因此缺字）。"""
    from fontTools.ttLib import TTFont
    c, _ = comp
    for f in ("brand-sans-400.woff2", "brand-sans-700.woff2"):
        cmap = TTFont(c / "assets" / "fonts" / f).getBestCmap()
        missing = [ch for ch in "示范品牌外贸新人入门" if ord(ch) not in cmap]
        assert not missing, (f, missing)


@pytest.fixture(scope="module")
def pip_comp(tmp_path_factory):
    """全程讲师小窗：pip_jobs.json 里有本课连续段且已导入 webm。"""
    import teacher_pip
    root = tmp_path_factory.mktemp("pip")
    course = make_unit(root)
    u = lib.read_json(root / "units" / "C-1" / "prod" / "timeline.json")
    rs = teacher_pip.runs(u)
    lib.write_json(root / "shared" / "clips" / "pip_jobs.json", {"jobs": [
        {"stem": r["stem"], "unit": u["unit"], "audio": f"shared/audio/{r['stem']}.mp3", "est": r["end"] - r["start"],
         "start": r["start"], "end": r["end"]} for r in rs]})
    for r in rs[:-1]:                                  # 最后一段故意不导入：应记为缺素材
        (root / "shared" / "clips" / f"{r['stem']}.webm").write_bytes(b"webm")
    build_comp.build("C-1", root=root, course=course)
    return root / "units" / "C-1" / "prod" / "comp", u, rs


def test_pip_replaces_big_avatar_window(pip_comp):
    c, u, rs = pip_comp
    m0 = (c / "compositions" / "mod-m0.html").read_text(encoding="utf-8")
    assert 'class="clip avwin"' not in m0 and "讲师视频待生成" not in m0
    assert f'src="assets/clips/{rs[0]["stem"]}.webm"' in m0 and 'class="clip pipv"' in m0
    assert 'class="clip pipbg"' in m0 and 'class="clip pipring"' in m0
    assert 'class="clip np"' in m0                     # 姓名牌仍在，挪到小窗旁
    assert (c / "assets" / "clips" / f'{rs[0]["stem"]}.webm').exists()


def test_pip_continues_across_modules_with_media_offset(pip_comp):
    import re
    c, u, rs = pip_comp
    r0 = rs[0]
    for m in u["modules"][1:]:
        if not (r0["start"] < m["start"] < r0["end"]):
            continue
        t = (c / "compositions" / f"mod-{m['code']}.html").read_text(encoding="utf-8")
        v = re.search(rf'<video id="pip-{m["code"]}-0-v"[^>]*>', t).group(0)
        assert 'data-start="0.000"' in v
        ms = float(re.search(r'data-media-start="([\d.]+)"', v).group(1))
        assert abs(ms - (m["start"] - r0["start"] + build_comp.AV_LEAD)) < 0.002
        break
    else:
        pytest.fail("夹具里第一段讲师连续段没有跨环节")


def test_pip_hidden_outside_teacher_runs(pip_comp):
    """对话角色说话时不显示小窗：每个小窗元素的时间都落在某个连续段内。"""
    import re
    c, u, rs = pip_comp
    for m in u["modules"]:
        t = (c / "compositions" / f"mod-{m['code']}.html").read_text(encoding="utf-8")
        for st, d in re.findall(r'class="clip pipbg"[^>]*data-start="([\d.]+)" data-duration="([\d.]+)"', t):
            a, b = m["start"] + float(st), m["start"] + float(st) + float(d)
            assert any(r["start"] - 0.01 <= a and b <= r["end"] + 0.01 for r in rs), (m["code"], a, b)


def test_pip_missing_clip_reported(pip_comp):
    c, u, rs = pip_comp
    miss = lib.read_json(c / "segments.json")["missing"]
    assert f'讲师小窗 {rs[-1]["stem"]}' in miss
    assert not any(x.startswith("讲师视频 AV-") for x in miss)   # 小窗模式不再需要开场/小结大窗口视频


def test_pip_patch_head_joins_original_run(tmp_path):
    """只重做开场一段讲师视频：新片段（join_next）播到第一个环节结束不淡出；原连续段（visible_from + join_prev）
    从第二个环节开头接上、不淡入，视频播放位置与原来一致（口型不变）。"""
    import re
    import teacher_pip
    root = tmp_path / "patch"
    course = make_unit(root)
    u = lib.read_json(root / "units" / "C-1" / "prod" / "timeline.json")
    r0 = teacher_pip.runs(u)[0]
    m0, m1 = u["modules"][0], u["modules"][1]
    assert r0["start"] < m1["start"] < r0["end"], "夹具第一段要跨环节"
    head = {"stem": "PIP-H", "unit": u["unit"], "audio": "x", "est": 1, "start": r0["start"], "end": m1["start"], "join_next": True}
    main = {"stem": r0["stem"], "unit": u["unit"], "audio": "x", "est": 1, "start": r0["start"], "end": r0["end"],
            "visible_from": m1["start"], "join_prev": True}
    lib.write_json(root / "shared" / "clips" / "pip_jobs.json", {"jobs": [head, main]})
    for s in ("PIP-H", r0["stem"]):
        (root / "shared" / "clips" / f"{s}.webm").write_bytes(b"webm")
    build_comp.build("C-1", root=root, course=course)
    c = root / "units" / "C-1" / "prod" / "comp" / "compositions"
    t0 = (c / f"mod-{m0['code']}.html").read_text(encoding="utf-8")
    t1 = (c / f"mod-{m1['code']}.html").read_text(encoding="utf-8")
    assert 'src="assets/clips/PIP-H.webm"' in t0 and f'src="assets/clips/{r0["stem"]}.webm"' not in t0
    assert 'src="assets/clips/PIP-H.webm"' not in t1
    assert not re.search(r'tl\.to\("#pip-' + m0["code"] + r'-0-bg[^;]*opacity:0', t0), "开场新片段在环节结尾不应淡出"
    v = re.search(rf'<video id="pip-{m1["code"]}-1-v"[^>]*>', t1).group(0)
    ms = float(re.search(r'data-media-start="([\d.]+)"', v).group(1))
    assert abs(ms - (m1["start"] - r0["start"] + build_comp.AV_LEAD)) < 0.002
    assert not re.search(r'tl\.fromTo\("#pip-' + m1["code"] + r'-1-bg', t1), "原连续段在接上处不应淡入"
