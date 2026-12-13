"""Seedream 出图：读 shared/storyboard/manifest.json，逐张生成 2560×1440 配图。

用法：python tools/seedream.py [--unit U] [--only ID] [--go]
不加 --go 时只列出待生成的张数，不发请求（防止误花钱）。已存在的图跳过。
产物：shared/storyboard/<id>.png 与 <id>.log.json（请求参数，不含密钥和参考图数据）
"""
from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

URL = "https://ark.cn-beijing.volces.com/api/v3/images/generations"


def _data_url(p: Path) -> str:
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def build_payload(item: dict, style: str, refs: dict, root: Path) -> dict:
    payload = {"model": lib.env("ARK_IMAGE_MODEL"), "prompt": f"{style}\n{item['prompt']}", "size": "2560x1440",
               "response_format": "b64_json", "watermark": False}
    imgs = [_data_url(root / refs[r]) for r in item.get("refs", [])]
    if imgs:
        payload["image"] = imgs
    return payload


def request_image(payload: dict) -> bytes:
    key = lib.env("ARK_API_KEY")
    r = requests.post(URL, json=payload, timeout=300,
                      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"出图请求失败 HTTP {r.status_code}：{r.text[:300].replace(key, '***')}")
    return base64.b64decode(r.json()["data"][0]["b64_json"])


def run(root: Path = lib.ROOT, unit: str | None = None, only: str | None = None, go: bool = False) -> None:
    sb = root / "shared" / "storyboard"
    m = lib.read_json(sb / "manifest.json")
    items = [i for i in m["items"] if (unit is None or i["unit"] == unit) and (only is None or i["id"] == only)
             and not (sb / f"{i['id']}.png").exists()]
    # 引用了还没生成的参考图（角色定妆）：先把参考图排进队列，保证人物长相一致
    need = {r for i in items for r in i.get("refs", []) if not (root / m.get("refs", {})[r]).exists()}
    first = [i for i in m["items"] if i["id"] in need and i not in items]
    items = first + items
    if not go:
        print(f"待生成 {len(items)} 张：{'、'.join(i['id'] for i in items) or '无'}（未加 --go，未发请求）")
        return
    for i in items:
        payload = build_payload(i, m["style"], m.get("refs", {}), root)
        (sb / f"{i['id']}.png").write_bytes(request_image(payload))
        lib.write_json(sb / f"{i['id']}.log.json", {k: v for k, v in payload.items() if k != "image"}
                       | {"refs": i.get("refs", [])})
        print(f"✓ {i['id']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit")
    ap.add_argument("--only")
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()
    run(unit=a.unit, only=a.only, go=a.go)
