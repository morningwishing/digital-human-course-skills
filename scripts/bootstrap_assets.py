# -*- coding: utf-8 -*-
"""下载或复制开源 SIL-OFL 字体至 assets/fonts/，用于字幕烧录与离线播放器字体子集化。

用法：
  python scripts/bootstrap_assets.py --download-fonts              # 从官方开源仓库拉取必需中英文字体
  python scripts/bootstrap_assets.py --download-fonts --all-cjk    # 额外拉取日/韩 CJK 字体
  python scripts/bootstrap_assets.py --copy-local <本地字体目录>    # 从本机已有字体目录快速复制
"""
from __future__ import annotations

import argparse
import shutil
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = REPO_ROOT / "assets" / "fonts"

CORE_FONTS = {
    "NotoSansSC-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf",
    "NotoSansSC-Bold.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Bold.otf",
    "NotoSerifSC-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/OTF/SimplifiedChinese/NotoSerifCJKsc-Regular.otf",
    "NotoSerifSC-Bold.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/OTF/SimplifiedChinese/NotoSerifCJKsc-Bold.otf",
    "LXGWWenKai-Regular.ttf": "https://raw.githubusercontent.com/lxgw/LxgwWenKai/main/fonts/TTF/LXGWWenKai-Regular.ttf",
    "LXGWWenKai-Medium.ttf": "https://raw.githubusercontent.com/lxgw/LxgwWenKai/main/fonts/TTF/LXGWWenKai-Medium.ttf",
    "InterVariable-latin.woff2": "https://cdn.jsdelivr.net/fontsource/fonts/inter:vf@latest/latin-wght-normal.woff2",
}

EXTRA_CJK_FONTS = {
    "NotoSansJP-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/Japanese/NotoSansCJKjp-Regular.otf",
    "NotoSansJP-Bold.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/Japanese/NotoSansCJKjp-Bold.otf",
    "NotoSerifJP-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/OTF/Japanese/NotoSerifCJKjp-Regular.otf",
    "NotoSerifJP-Bold.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/OTF/Japanese/NotoSerifCJKjp-Bold.otf",
    "NotoSansKR-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/Korean/NotoSansCJKkr-Regular.otf",
    "NotoSansKR-Bold.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/Korean/NotoSansCJKkr-Bold.otf",
    "NotoSerifKR-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/OTF/Korean/NotoSerifCJKkr-Regular.otf",
    "NotoSerifKR-Bold.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/OTF/Korean/NotoSerifCJKkr-Bold.otf",
}


def download_fonts(include_all_cjk: bool = False) -> None:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    targets = dict(CORE_FONTS)
    if include_all_cjk:
        targets.update(EXTRA_CJK_FONTS)
    for fname, url in targets.items():
        dst = FONTS_DIR / fname
        if dst.exists() and dst.stat().st_size > 10_000:
            print(f"[SKIP] {fname} already exists ({dst.stat().st_size:,} bytes)")
            continue
        print(f"[GET ] {fname} <- {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "digital-human-course-skills/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, dst.open("wb") as out:
            shutil.copyfileobj(resp, out)
        print(f"[OK  ] {fname} ({dst.stat().st_size:,} bytes)")


def copy_local(src_dir: Path) -> None:
    if not src_dir.exists():
        raise FileNotFoundError(f"本地字体目录不存在：{src_dir}")
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    copied = 0
    for f in src_dir.iterdir():
        if f.is_file() and f.suffix.lower() in {".otf", ".ttf", ".woff2"}:
            dst = FONTS_DIR / f.name
            shutil.copy2(f, dst)
            copied += 1
            print(f"[COPY] {f.name} ({dst.stat().st_size:,} bytes)")
    print(f"完成本地字体复制，共 {copied} 个文件 -> {FONTS_DIR}")


def main() -> int:
    ap = argparse.ArgumentParser(description="准备 SIL-OFL 开源字体资产")
    ap.add_argument("--download-fonts", action="store_true", help="从官方开源仓库下载字体")
    ap.add_argument("--all-cjk", action="store_true", help="一并下载日/韩 CJK 字体")
    ap.add_argument("--copy-local", type=str, help="从本机已有字体目录快速复制")
    args = ap.parse_args()

    if args.copy_local:
        copy_local(Path(args.copy_local))
        return 0
    if args.download_fonts:
        download_fonts(include_all_cjk=args.all_cjk)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
