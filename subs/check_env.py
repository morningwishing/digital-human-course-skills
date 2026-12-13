# -*- coding: utf-8 -*-
"""制作环境自检（只读、免费、不打印任何密钥值）。

用法：python check_env.py [项目根目录]
检查：Python 依赖、ffmpeg（含 ass 字幕滤镜）、Node、hyperframes、项目 .env / .env.local 里需要的变量是否存在；
若蝉镜凭证齐全，再查一次蝉豆余额（免费接口）。
"""
from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
NEED = {
    "火山语音": ["VOLC_API_KEY", "VOLC_TTS_RESOURCE_ID"],
    "火山语音识别（质检，可选）": ["VOLC_ASR_RESOURCE_ID"],
    "火山出图": ["ARK_API_KEY", "ARK_IMAGE_MODEL"],
    "蝉镜数字人": ["CHANJING_APP_ID", "CHANJING_SECRET_KEY"],
}
ok_all = True


def line(ok: bool, name: str, note: str = "") -> None:
    global ok_all
    ok_all &= ok
    print(("✓ " if ok else "✗ ") + name + (f"：{note}" if note else ""))


for mod in ("requests", "numpy", "scipy", "faster_whisper"):
    try:
        importlib.import_module(mod)
        line(True, f"Python 模块 {mod}")
    except Exception:
        line(False, f"Python 模块 {mod}", "未安装（pip install 同名包；faster_whisper 对应 faster-whisper）")
ff = shutil.which("ffmpeg")
line(bool(ff), "ffmpeg")
if ff:
    flt = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, errors="ignore").stdout
    line(" ass " in flt, "ffmpeg 的 ass 字幕滤镜（烧字幕需要）")
line(bool(shutil.which("node")), "Node.js（HyperFrames 渲染需要）")
line(bool(shutil.which("npx")), "npx")

env = {}
for name in (".env", ".env.local"):
    p = ROOT / name
    if p.exists():
        for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                env[k.strip()] = bool(v.strip().strip("\"'"))
line((ROOT / ".gitignore").exists() and ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8", errors="ignore"),
     ".gitignore 已忽略 .env", "没有忽略就先加上，再放密钥")
for grp, keys in NEED.items():
    miss = [k for k in keys if not env.get(k)]
    if miss and "可选" in grp:
        print("- " + grp + "：缺 " + "、".join(miss) + "（可选，不影响开工）")
        continue
    line(not miss, grp, "缺 " + "、".join(miss) if miss else "变量齐全")
if all(env.get(k) for k in NEED["蝉镜数字人"]) and (ROOT / "tools" / "chanjing_api.py").exists():
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        import chanjing_api as C
        print(f"  蝉豆余额：{C.Client.from_env().balance()}")
    except Exception as e:  # noqa: BLE001
        print("  查余额失败：", str(e)[:80])
print("\n全部通过" if ok_all else "\n有未通过项，先处理再开工")
sys.exit(0 if ok_all else 1)  # 退出码供 wf.py 与工作平台判断
