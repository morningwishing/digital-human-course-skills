"""全程讲师小窗（右下角圆形头像）：讲师连续讲话的片段按时间轴原位拼成一条配音 → 蝉镜绿幕生成 → 抠像裁头肩。

连续段：讲师开场（AV）、讲解（VO）和中间的答题定格（QZ，不说话）连成一段；对话角色（CH）开口就断开。
整段一次生成，句子之间的停顿里讲师有自然的待机动作，不会一段一段跳。

用法：
  python tools/teacher_pip.py prep --unit U                       拼配音 shared/audio/PIP-U-<a,b,…>.mp3，写 shared/clips/pip_jobs.json
  python tools/chanjing_api.py run --jobs pip --unit U --green [--go]
  python tools/chanjing.py ingest --jobs pip --unit U --pip       抠像 + 裁头肩 → shared/clips/PIP-U-x.webm
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

TEACHER_KINDS = {"AV", "VO", "QZ"}


def runs(u: dict) -> list[dict]:
    out, cur = [], None
    for c in u["cues"]:
        if c["kind"] not in TEACHER_KINDS:
            cur = None
            continue
        if not c.get("audio"):
            continue
        if cur is None:
            cur = {"items": []}
            out.append(cur)
        cur["items"].append({"audio": c["audio"][0], "start": c["start"], "speech": c["speech"]})
    for k, r in enumerate(out):
        r["stem"] = f"PIP-{u['unit']}-{chr(ord('a') + k)}"
        r["start"] = r["items"][0]["start"]
        r["end"] = round(max(i["start"] + i["speech"] for i in r["items"]), 3)
    return out


def mix(r: dict, root: Path, out: Path) -> Path:
    """各句配音放到相对连续段开头的原位置，其余补静音，总长 = end - start。"""
    args, pads = ["ffmpeg", "-v", "error", "-y"], []
    for k, it in enumerate(r["items"]):
        args += ["-i", str(root / "shared" / "audio" / f"{it['audio']}.mp3")]
        ms = round((it["start"] - r["start"]) * 1000)
        pads.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=mono,adelay={ms}|{ms}[a{k}]")
    n = len(r["items"])
    fc = ";".join(pads) + ";" + "".join(f"[a{k}]" for k in range(n)) + \
        f"amix=inputs={n}:normalize=0:duration=longest,apad,atrim=0:{r['end'] - r['start']:.3f}[o]"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(args + ["-filter_complex", fc, "-map", "[o]", "-c:a", "libmp3lame", "-q:a", "2", str(out)], check=True)
    return out


def prep(u: dict, root: Path = lib.ROOT) -> list[dict]:
    jobs = []
    for r in runs(u):
        mix(r, root, root / "shared" / "audio" / f"{r['stem']}.mp3")
        jobs.append({"stem": r["stem"], "unit": u["unit"], "audio": f"shared/audio/{r['stem']}.mp3",
                     "est": round(r["end"] - r["start"], 3), "start": r["start"], "end": r["end"]})
    path = root / "shared" / "clips" / "pip_jobs.json"
    old = lib.read_json(path)["jobs"] if path.exists() else []
    lib.write_json(path, {"jobs": [j for j in old if j["unit"] != u["unit"]] + jobs})
    return jobs


def load(unit: str, root: Path = lib.ROOT) -> list[dict]:
    """本课的连续段（不管 webm 是否已导入；有清单就进入小窗模式，缺的由合成记为缺素材）。"""
    path = root / "shared" / "clips" / "pip_jobs.json"
    if not path.exists():
        return []
    return [j for j in lib.read_json(path)["jobs"] if j["unit"] == unit]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prep"])
    ap.add_argument("--unit", required=True)
    a = ap.parse_args()
    u = lib.read_json(lib.ROOT / "units" / a.unit / "prod" / "timeline.json")
    for j in prep(u):
        print(f"{j['stem']}  {j['start']:.3f} → {j['end']:.3f}（{j['est']:.1f} 秒）  {j['audio']}")
