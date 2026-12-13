import pytest

import lib


def test_json_roundtrip_chinese(tmp_path):
    p = tmp_path / "a.json"
    lib.write_json(p, {"标题": "询盘 FOB"})
    assert lib.read_json(p) == {"标题": "询盘 FOB"}
    assert "询盘" in p.read_bytes().decode("utf-8")


def test_env_missing_key_message_has_no_value(tmp_path, monkeypatch):
    envf = tmp_path / ".env"
    envf.write_text("SECRET_A=abc123456789\n", encoding="utf-8")
    monkeypatch.setattr(lib, "ENV_FILE", envf)
    lib._env_cache.clear()
    assert lib.env("SECRET_A") == "abc123456789"
    with pytest.raises(KeyError) as e:
        lib.env("NOT_THERE")
    assert "abc123456789" not in str(e.value)
    assert "NOT_THERE" in str(e.value)


def test_env_empty_value_is_missing(tmp_path, monkeypatch):
    envf = tmp_path / ".env"
    envf.write_text("EMPTY=\n", encoding="utf-8")
    monkeypatch.setattr(lib, "ENV_FILE", envf)
    lib._env_cache.clear()
    with pytest.raises(KeyError):
        lib.env("EMPTY")


def test_no_partial_secret_helper():
    """报错里不得出现密钥任何片段（末 4 位也不行）：不再提供 mask。"""
    assert not hasattr(lib, "mask")


def test_ffprobe_duration(tmp_path):
    import subprocess
    out = tmp_path / "t.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1.5", str(out)], check=True)
    assert abs(lib.ffprobe_duration(out) - 1.5) < 0.02


def test_env_local_overrides_env(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("A=1" + chr(10) + "B=2" + chr(10), encoding="utf-8")
    (tmp_path / ".env.local").write_text("B=local" + chr(10), encoding="utf-8")
    monkeypatch.setattr(lib, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(lib, "_env_cache", None)
    assert lib.env("A") == "1" and lib.env("B") == "local"
