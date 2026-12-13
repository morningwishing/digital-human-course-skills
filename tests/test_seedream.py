import base64

import pytest

import lib
import seedream

PNG_1PX = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    sb = tmp_path / "shared" / "storyboard"
    sb.mkdir(parents=True)
    (sb / "ref_lin.png").write_bytes(PNG_1PX)
    lib.write_json(sb / "manifest.json", {
        "style": "扁平插画，暖色", "refs": {"lin": "shared/storyboard/ref_lin.png"},
        "items": [{"id": "IMG-1-a", "unit": "1", "refs": ["lin"], "prompt": "小林在工厂"},
                  {"id": "IMG-2-a", "unit": "2", "refs": [], "prompt": "港口"}]})
    calls = []

    def fake_post(payload):
        calls.append(payload)
        return PNG_1PX

    monkeypatch.setattr(seedream, "request_image", fake_post)
    monkeypatch.setattr(seedream.lib, "env", lambda k: "model-x")
    return tmp_path, calls


def test_default_is_dry(manifest, capsys):
    root, calls = manifest
    seedream.run(root=root)
    assert calls == []
    assert "2 张" in capsys.readouterr().out


def test_go_generates_and_logs(manifest):
    root, calls = manifest
    seedream.run(root=root, go=True)
    assert len(calls) == 2
    sb = root / "shared" / "storyboard"
    assert (sb / "IMG-1-a.png").exists()
    log = lib.read_json(sb / "IMG-1-a.log.json")
    assert "扁平插画" in log["prompt"] and "image" not in log


def test_skip_existing(manifest):
    root, calls = manifest
    seedream.run(root=root, go=True)
    seedream.run(root=root, go=True)
    assert len(calls) == 2


def test_unit_and_only_filter(manifest):
    root, calls = manifest
    seedream.run(root=root, go=True, unit="2")
    assert [c["prompt"].endswith("港口") for c in calls] == [True]
    seedream.run(root=root, go=True, only="IMG-1-a")
    assert len(calls) == 2


def test_payload_has_refs_as_data_url(manifest, monkeypatch):
    root, calls = manifest
    monkeypatch.setattr(seedream.lib, "env", lambda k: "model-x")
    seedream.run(root=root, go=True, only="IMG-1-a")
    p = calls[0]
    assert p["model"] == "model-x" and p["size"] == "2560x1440" and p["watermark"] is False
    assert p["image"][0].startswith("data:image/png;base64,")


def test_unit_filter_pulls_in_missing_cast_refs_first(tmp_path, monkeypatch):
    """按课时出图时，参考图（角色定妆）还没生成，要先把它们一并生成，再出引用它的配图。"""
    sb = tmp_path / "shared" / "storyboard"
    sb.mkdir(parents=True)
    lib.write_json(sb / "manifest.json", {
        "style": "s", "refs": {"CAST-lin": "shared/storyboard/CAST-lin.png"},
        "items": [{"id": "CAST-lin", "unit": None, "refs": [], "prompt": "定妆"},
                  {"id": "IMG-1-b", "unit": "1", "refs": ["CAST-lin"], "prompt": "情景"},
                  {"id": "IMG-2-a", "unit": "2", "refs": [], "prompt": "港口"}]})
    calls = []
    monkeypatch.setattr(seedream, "request_image", lambda p: calls.append(p["prompt"]) or PNG_1PX)
    monkeypatch.setattr(seedream.lib, "env", lambda k: "model-x")
    seedream.run(root=tmp_path, unit="1", go=True)
    assert [c.split("\n")[1] for c in calls] == ["定妆", "情景"]
    assert (sb / "CAST-lin.png").exists() and not (sb / "IMG-2-a.png").exists()
