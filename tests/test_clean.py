"""开源仓库洁净度与安全校验：确保无真实密钥、无本机私有路径、无误混入第三方遗留标记。"""
import hashlib
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = ["tools", "animated", "subs", "player/src", "player/i18n", "tests", "prompts", "templates", "skills", "scripts"]
SKIP_FILES = {"test_clean.py", "test_chanjing_api.py"}
TEXT_EXT = {".py", ".js", ".mjs", ".html", ".css", ".json", ".md", ".txt", ".mdc"}
FORBIDDEN_CI = [
    "iflytekqd", "175.24.41.139", "lingxiaoqi",
    "e:\\terry", "e:/terry", "c:\\users\\cc", "c:/users/cc",
    "127.0.0.1:4780", "ai-workspace",
]
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKLT[A-Za-z0-9]{16,}"),
]
SKIP_PARTS = {"__pycache__", "vendor", "node_modules", ".git", ".wf"}


def _text_files():
    for d in SCAN_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix in TEXT_EXT and not SKIP_PARTS & set(p.parts) and p.name not in SKIP_FILES:
                yield p


def test_no_forbidden_strings_or_secrets():
    hits = []
    for p in _text_files():
        t = p.read_text(encoding="utf-8", errors="ignore")
        low = t.lower()
        hits += [f"{p.relative_to(ROOT)}: {w}" for w in FORBIDDEN_CI if w in low]
        hits += [f"{p.relative_to(ROOT)}: secret pattern {r.pattern}" for r in SECRET_PATTERNS if r.search(t)]
    assert not hits, "出现禁用字符串或疑似密钥：\n" + "\n".join(hits)


def test_no_env_local_committed():
    assert not (ROOT / ".env.local").exists(), ".env.local 不得存在于开源仓库中"
    assert not (ROOT / ".env").exists(), ".env 不得存在于开源仓库中"


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_no_company_assets():
    env_dir = os.environ.get("COMPANY_SHARED_DIR", "")
    if not env_dir or not Path(env_dir).exists():
        pytest.skip("未设置本地比对目录 COMPANY_SHARED_DIR，跳过可选素材哈希比对")
    company_shared = Path(env_dir)
    company = {_sha(p) for p in company_shared.rglob("*") if p.is_file() and p.stat().st_size > 0}
    ours = [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
            and p.stat().st_size > 0]
    dup = [str(p.relative_to(ROOT)) for p in ours if _sha(p) in company]
    assert not dup, "混入了受限素材：\n" + "\n".join(dup)
