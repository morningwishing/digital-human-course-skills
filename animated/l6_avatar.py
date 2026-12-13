# -*- coding: utf-8 -*-
"""第 6 课多语种讲师画面：按每种语言的讲解音频（l6_voice.py 产出的 narration/<段>.wav），用蝉镜数字人（思妍-教育）
重新对口型，绿幕底，下载到 shared/clips/raw_l6/<语言>/<段>.mp4。

用法：
  python animated/l6_avatar.py [语言...] [--only 段名] [--go]
  不加 --go 只列出待生成段数、时长和预计蝉豆，不发请求（防止误花钱）；已下载的段跳过；
  已提交但没下完的段（.pending.json）接着等原任务，绝不重复提交。
"""
from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
import lib  # noqa: E402
import chanjing_api as C  # noqa: E402

LANGS = ("zh", "en", "ja", "ko")
STEMS = ("PIP-2-a", "PIP-2-b", "PIP-2-c", "PIP-2-a0")   # a0：开场半身像专用（PIP-2-a 前 10.2 秒；2026-10-19 开头改成“大家好，我是思妍”后单独重做）
RAW = ROOT / "shared" / "clips" / "raw_l6"


def audio_of(lang: str, stem: str) -> Path:
    d = HERE / ("l6-full" if lang == "zh" else f"l6-{lang}") / "assets" / "audio" / "narration"
    return d / f"{stem}.wav"


def todo(langs, only=None) -> list[tuple[str, str, float]]:
    out = []
    for lg in langs:
        for st in STEMS:
            if only and st != only:
                continue
            if (RAW / lg / f"{st}.mp4").exists() or not audio_of(lg, st).exists():
                continue
            out.append((lg, st, lib.ffprobe_duration(audio_of(lg, st))))
    return out


def main(argv: list[str]) -> None:
    go = "--go" in argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    langs = [a for a in argv if a in LANGS] or list(LANGS)
    jobs = todo(langs, only)
    beans = sum(math.ceil(d) * C.BEANS_PER_SEC for _, _, d in jobs)
    print(f"待生成 {len(jobs)} 段，共 {sum(d for *_, d in jobs):.1f} 秒，预计约 {beans} 蝉豆："
          + "、".join(f"{lg}/{st}" for lg, st, _ in jobs))
    if not go or not jobs:
        if not go:
            print("未加 --go，未发请求")
        return
    c = C.Client.from_env()
    import requests
    c.http = requests.Session()          # 复用连接：频繁查进度时不再耗尽本机端口（WinError 10048）
    have = c.balance()
    if have < beans:
        raise SystemExit(f"蝉豆余额不足：需要约 {beans}，账户剩 {have}")
    person, fig = c.find_person()
    if not fig.get("bg_replace"):
        raise SystemExit(f"“{person['name']}”的 {fig['type']} 姿态不能换背景")
    print(f"余额 {have}；形象 {person['name']}（{fig['type']} {fig['width']}×{fig['height']}），绿幕底")
    for lg, st, d in jobs:
        dst_dir = RAW / lg
        dst_dir.mkdir(parents=True, exist_ok=True)
        pend = dst_dir / f"{st}.pending.json"
        if pend.exists():
            info = lib.read_json(pend)
            vid, fid, payload = info["video_id"], info["file_id"], info["payload"]
            print(f"↻ {lg}/{st} 接着等上次提交的任务 {vid}（不重复扣费）", flush=True)
        else:
            mp3 = dst_dir / f"{st}.mp3"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(audio_of(lg, st)), "-ar", "48000", "-ac", "1", "-b:a", "192k", str(mp3)], check=True)
            fid = c.upload(mp3)
            payload = C.video_payload(person["id"], fig, fid, green=True)
            vid = c.create_video(payload)
            lib.write_json(pend, {"video_id": vid, "file_id": fid, "payload": payload})
            print(f"↑ {lg}/{st} 已提交（{d:.1f} 秒），任务 {vid}", flush=True)
        for k in range(30):                  # 网络波动（连接被重置、端口占满）：等 10 秒再查，任务在蝉镜那边照常生成
            try:
                info = c.wait_video(vid)
                break
            except requests.exceptions.ConnectionError as e:
                print(f"  网络波动，10 秒后重试（{k + 1}）：{str(e)[:60]}", flush=True)
                c.sleep(10)
        else:
            raise SystemExit(f"{lg}/{st} 多次查询失败，任务号 {vid} 已保存，稍后重跑会接着等")
        out = c.download(info["video_url"], dst_dir / f"{st}.mp4")
        lib.write_json(dst_dir / f"{st}.api.json", {"video_id": vid, "file_id": fid, "duration": info.get("duration"), "payload": payload})
        pend.unlink(missing_ok=True)
        print(f"✓ {lg}/{st} → {out}（{lib.ffprobe_duration(out):.2f} 秒，配音 {d:.2f} 秒）", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
