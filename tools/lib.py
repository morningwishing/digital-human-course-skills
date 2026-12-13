"""公共库：路径、UTF-8 读写、密钥读取、ffprobe。所有脚本都从这里取路径，不写死盘符。"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SHARED = ROOT / "shared"
UNITS_DIR = ROOT / "units"
REVIEW = ROOT / "review"
WORK = ROOT / "work"
ENV_FILE = ROOT / ".env"

_env_cache: dict[str, str] = {}


def read_json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_json(p: Path, obj: Any) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def _load_env() -> dict[str, str]:
    """读 .env，再用 .env.local 覆盖（两者都被 .gitignore 忽略；第三方平台密钥放 .env.local）。"""
    global _env_cache
    if not _env_cache:
        _env_cache = {}
        for f in (ENV_FILE, ENV_FILE.with_name(".env.local")):
            if not f.exists():
                continue
            for line in f.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    _env_cache[k.strip()] = v.split(" #", 1)[0].strip().strip('"')
    return _env_cache


def env(key: str) -> str:
    """取密钥。缺失或为空时报错，报错信息只含变量名，不含任何值。"""
    v = _load_env().get(key, "")
    if not v:
        raise KeyError(f"缺少配置变量 {key}（.env 或 .env.local）")
    return v


def units() -> list[str]:
    import script_src  # data/script_src.py（pytest.ini 已把 data 加进路径）
    return [u.d["id"] for u in script_src.UNITS]


def ffprobe_duration(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
