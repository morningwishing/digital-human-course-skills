"""分段渲染 + 内容指纹缓存：只重渲染画面有变化的段，再拼成整片。

用法：python tools/render_segments.py <课时> [--force] [--only m1,m3]
流程：
  1. 读 build_comp.py 生成的 comp/segments.json（每个模块一段，边界已对齐到帧）。
  2. 每段算指纹 = 段页面 + 模块页面 + 两者引用的全部素材文件内容 + 渲染器版本/帧率。
     指纹没变 → 直接用缓存（prod/segcache/<段>-<指纹>.mp4）；变了才调 hyperframes 渲染这一段（无声）。
  3. 各段按实际帧范围裁剪后拼接（段本身多渲 2 帧余量；段长只取决于模块自身时长，前面段变长变短不影响后面段的缓存）。
  4. 声音不进渲染：按 segments.json 里的清单用 numpy 混音（配音、对白 + 背景音乐随语音压低），几秒完成。
  5. 交给 finish.py：响度 −16 LUFS、H.264 转码、封面、字幕文件。
所以：只改配音 → 0 段重渲染；改一句讲解的画面 → 只重渲染它所在的那一段。
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
from build_comp import HF_VERSION, npx_env  # noqa: E402

HF = f"hyperframes@{HF_VERSION}"
SR = 48000
# 强制普通截图：渲染器的快速截帧（drawElement，--experimental-fast-capture）在第 1 课样片里漏画了对话回顾的
# 情景图和气泡（hyperframes snapshot 普通截图正常）。写进指纹，切换截帧方式后旧缓存自动失效。
CAPTURE_TAG = "screenshot-capture"
REF = re.compile(r"""(?:src|href)=["'](assets/[^"']+)["']|url\(\s*["']?(assets/[^)"']+)["']?\s*\)""")


def sh(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    if kw.setdefault("text", True):
        kw.update(encoding="utf-8", errors="ignore")
    return subprocess.run(cmd, capture_output=True, **kw)


def fingerprint(comp: Path, files: list[str]) -> str:
    """页面文本 + 引用到的素材内容，一起做 sha256。"""
    h = hashlib.sha256(f"{HF}|30fps|v1|{CAPTURE_TAG}".encode())
    seen, todo = set(), list(files)
    while todo:
        rel = todo.pop(0)
        if rel in seen:
            continue
        seen.add(rel)
        p = comp / rel
        if not p.exists():
            h.update(f"缺失:{rel}".encode())
            continue
        data = p.read_bytes()
        h.update(rel.encode() + hashlib.sha256(data).digest())
        if p.suffix == ".html":
            for m in REF.finditer(data.decode("utf-8", "ignore")):
                todo.append(m.group(1) or m.group(2))
    return h.hexdigest()[:20]


def frames_of(p: Path) -> int:
    out = sh(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets",
              "-of", "csv=p=0", str(p)]).stdout.strip()
    return int(out or 0)


def render_seg(comp: Path, seg: dict, dst: Path):
    tmp = comp / "renders" / f"_{seg['code']}.mp4"
    tmp.parent.mkdir(exist_ok=True)
    t = time.time()
    for attempt in range(3):                          # 渲染器偶发浏览器崩溃（Target closed）：自动重试 2 次
        tmp.unlink(missing_ok=True)
        r = sh([shutil.which("npx"), "--yes", HF, "render", "-c", seg["file"], "-o", str(tmp), "--quiet",
                "--no-experimental-fast-capture"], cwd=comp, env=npx_env())
        if r.returncode == 0 and tmp.exists():
            break
        print(f"  段 {seg['code']} 第 {attempt + 1} 次渲染失败，重试…", flush=True)
    else:
        sys.exit(f"段 {seg['code']} 渲染失败：\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    want, got = seg.get("len", seg["f1"] - seg["f0"]), frames_of(tmp)
    if got != want:                                   # 帧数必须严格一致，否则拼接后声画会错位
        sys.exit(f"段 {seg['code']} 帧数 {got} ≠ 应有 {want}，停止（请检查 segments.json）")
    shutil.move(str(tmp), dst)
    print(f"  渲染 {seg['code']}：{want} 帧，用时 {time.time() - t:.0f}s", flush=True)


def decode(p: Path) -> np.ndarray:
    raw = sh(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], text=False).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


def mix_audio(comp: Path, spec: dict, out: Path):
    """配音 / 音效按起点叠加；背景音乐循环铺满，说话时压低（与整片渲染时的 BGM 自动压低规则相同）。"""
    n = int(round(spec["frames"] / spec["fps"] * SR))
    buf = np.zeros((n, 2), dtype=np.float32)
    cache: dict[str, np.ndarray] = {}
    for a in spec["audio"]:
        x = cache.setdefault(a["src"], decode(comp / a["src"]))
        i = int(round(a["start"] * SR))
        if i >= n:
            continue
        k = min(len(x), n - i)
        buf[i:i + k] += x[:k] * float(a["vol"])
    bgm_p = comp / "assets" / "audio" / "bgm_loop.mp3"
    if bgm_p.exists():
        b = decode(bgm_p)
        bgm = np.tile(b, (n // len(b) + 1, 1))[:n]
        hi, lo = spec["bgm"]
        t = np.arange(n) / SR
        g = np.full(n, hi, dtype=np.float32)
        for a0, b0 in spec["duck"]:                   # 0.25 秒压到 lo，说完 0.15 秒后 0.6 秒回到 hi
            s0, s1, e0, e1 = max(0, a0 - .25), a0, b0 + .15, b0 + .75
            seg = (t >= s0) & (t < e1)
            gg = np.where(t < s1, hi + (lo - hi) * (t - s0) / max(1e-6, s1 - s0),
                          np.where(t < e0, lo, lo + (hi - lo) * (t - e0) / .6))
            g[seg] = np.minimum(g[seg], gg[seg])
        buf += bgm * g[:, None]
    out.write_bytes(b"")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", str(out)],
                       input=buf.tobytes(), capture_output=True)
    if p.returncode:
        sys.exit("混音写出失败：" + p.stderr.decode()[-500:])


def main(uid: str, root: Path = lib.ROOT, force: bool = False, only: set | None = None, draft: bool = False) -> Path:
    """draft=True 才允许带占位卡（缺配图 / 讲师视频）或估算时长渲染，用于版式草样；正式成片一律拒绝。"""
    prod = root / "units" / uid / "prod"
    comp = prod / "comp"
    spec = lib.read_json(comp / "segments.json")
    est = lib.read_json(prod / "timeline.json").get("estimated") or []
    if not draft and (spec.get("missing") or est):
        sys.exit(f"课时 {uid} 素材不全，拒绝渲染正式成片（草样请加 --draft）："
                 + "；".join(spec.get("missing", [])[:8] + ([f"估算时长 {len(est)} 段：{est[:4]}"] if est else [])))
    cache = prod / "segcache"
    cache.mkdir(exist_ok=True)
    t0 = time.time()
    parts, redo = [], 0
    for seg in spec["segments"]:
        fp = fingerprint(comp, [seg["file"], f"compositions/mod-{seg['code']}.html"])
        dst = cache / f"{seg['code']}-{fp}.mp4"
        if force or (only and seg["code"] in only) or not dst.exists():
            render_seg(comp, seg, dst)
            redo += 1
        else:
            print(f"  复用 {seg['code']}（指纹 {fp}，画面未变）", flush=True)
        parts.append(dst)
    out = root / "units" / uid / "out"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        # 每段按它在全片中的实际帧范围裁剪（段本身多渲了 2 帧余量），再拼接；成片后期还会统一转码，这里用高质量中间编码
        video = Path(td) / "video.mp4"
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for p in parts:
            cmd += ["-i", str(p)]
        fl = "".join(f"[{k}:v]trim=end_frame={sg['f1'] - sg['f0']},setpts=PTS-STARTPTS[v{k}];" for k, sg in enumerate(spec["segments"]))
        fl += "".join(f"[v{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[out]"
        r = sh(cmd + ["-filter_complex", fl, "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(video)])
        if r.returncode:
            sys.exit("拼接失败：" + r.stderr[-800:])
        got = frames_of(video)
        if got != spec["frames"]:
            sys.exit(f"拼接后帧数 {got} ≠ 时间轴 {spec['frames']}")
        wav = Path(td) / "mix.wav"
        mix_audio(comp, spec, wav)
        raw = out / f"{uid}_raw.mkv"
        r = sh(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "pcm_f32le",
                "-shortest", str(raw)])
        if r.returncode:
            sys.exit("合流失败：" + r.stderr[-800:])
    print(f"画面：{len(parts)} 段，重渲染 {redo} 段；拼接 + 混音完成（{time.time() - t0:.0f}s）→ {raw.name}", flush=True)
    import finish
    return finish.main(uid, raw, root)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    main(a[0], force="--force" in a, only=set(a[a.index("--only") + 1].split(",")) if "--only" in a else None,
         draft="--draft" in a)
