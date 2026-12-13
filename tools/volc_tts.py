"""火山豆包语音合成：逐句合成，按角色的 gap 秒静音拼接，spans 由各句实际时长累加。

用法：
  python tools/volc_tts.py probe <voice_type> "<文本>"   真实调用一次，产出 work/probe_<voice>.mp3
  python tools/volc_tts.py run [--unit U] [--force] [--go]   不加 --go 只列清单（付费闸门）
  python tools/volc_tts.py audition                    每个角色合成一句样音到 review/试听/
产物：shared/audio/<stem>.mp3 与 <stem>.json {stem, duration, sentences, spans}
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
OK_CODES = {0, 20000000}
END_CODE = 20000000        # 合成结束标记
SAMPLE_RATE = 24000


def parse_audio(lines) -> bytes:
    """响应可能是整段 JSON，也可能是逐行 JSON 分块；把各块 data（base64）拼起来。
    必须收到 code=20000000 的结束标记，否则视为数据流被截断（不能静默收下残缺音频）。"""
    out, finished = b"", False
    for line in lines:
        if isinstance(line, bytes):
            line = line.decode("utf-8")
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line:
            continue
        j = json.loads(line)
        code = j.get("code", 0)
        if code not in OK_CODES:
            raise RuntimeError(f"配音接口返回错误 code={code}：{j.get('message', '')}")
        if code == END_CODE:
            finished = True
        if j.get("data"):
            out += base64.b64decode(j["data"])
    if not finished:
        raise RuntimeError("配音数据流没有收到结束标记，可能被截断，请重试")
    return out


def synth_sentence(text: str, voice_type: str, speed: float) -> bytes:
    key = lib.env("VOLC_API_KEY")
    headers = {"X-Api-Key": key, "X-Api-Resource-Id": lib.env("VOLC_TTS_RESOURCE_ID"),
               "X-Api-Request-Id": str(uuid.uuid4()), "Content-Type": "application/json"}
    body = {"user": {"uid": "course-pipeline"},
            "req_params": {"text": text, "speaker": voice_type,
                           "audio_params": {"format": "mp3", "sample_rate": SAMPLE_RATE,
                                            "speech_rate": round((speed - 1.0) * 100)}}}
    r = requests.post(URL, headers=headers, json=body, stream=True, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"配音请求失败 HTTP {r.status_code}：{r.text[:300].replace(key, '***')}")
    audio = parse_audio(r.iter_lines())
    if not audio:
        raise RuntimeError(f"配音接口没有返回音频：{text[:20]}")
    return audio


def _wav(src: Path, dst: Path) -> float:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ar", str(SAMPLE_RATE), "-ac", "1", str(dst)],
                   check=True)
    return lib.ffprobe_duration(dst)


def assemble(sentence_mp3s: list[Path], gap: float, out: Path) -> list[list[float]]:
    """把逐句音频按 gap 秒静音拼成一段，返回每句在整段里的 [起, 止]。"""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        silence = td / "gap.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"anullsrc=r={SAMPLE_RATE}:cl=mono", "-t", f"{gap}", str(silence)], check=True)
        listing, spans, t = [], [], 0.0
        for i, p in enumerate(sentence_mp3s):
            w = td / f"{i}.wav"
            d = _wav(p, w)
            if i:
                listing.append(silence)
                t += gap
            listing.append(w)
            spans.append([round(t, 3), round(t + d, 3)])
            t += d
        lst = td / "list.txt"
        lst.write_text("".join(f"file '{x.as_posix()}'\n" for x in listing), encoding="utf-8")
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c:a", "libmp3lame", "-b:a", "128k", str(out)], check=True)
    return spans


def _up_to_date(meta: Path, j: dict, v: dict) -> bool:
    """已配好且与当前讲稿一致：句子、音色、语速都没变。"""
    if not meta.exists():
        return False
    m = lib.read_json(meta)
    return (m.get("sentences") == j["sentences"] and m.get("voice_type", v["voice_type"]) == v["voice_type"]
            and m.get("speed", v.get("speed", 1.0)) == v.get("speed", 1.0))


def _part_path(parts_dir: Path, text: str, v: dict) -> Path:
    """逐句缓存：文件名带“音色 | 语速 | 文本”的指纹，中途失败重跑时已合成的句子不再付费。"""
    key = hashlib.sha1(f'{v["voice_type"]}|{v.get("speed", 1.0)}|{text}'.encode("utf-8")).hexdigest()[:12]
    return parts_dir / f"{key}.mp3"


def run(root: Path = lib.ROOT, unit: str | None = None, force: bool = False, go: bool = False) -> None:
    """不加 go 只列出待合成的段数和字数，不发请求（付费闸门）。"""
    jobs_file = lib.read_json(root / "shared" / "audio" / "tts_jobs.json")
    voices = jobs_file["voices"]
    todo = [j for j in jobs_file["jobs"] if unit is None or j["unit"] == unit]
    audio_dir = root / "shared" / "audio"
    if not force:
        todo = [j for j in todo if not _up_to_date(audio_dir / f"{j['stem']}.json", j, voices[j["voice"]])]
    n_sent = sum(len(j["sentences"]) for j in todo)
    n_char = sum(len(s) for j in todo for s in j["sentences"])
    if not go:
        print(f"待合成 {len(todo)} 段，共 {n_sent} 句、{n_char} 字（未加 --go，未发请求）")
        return
    for j in todo:
        v = voices[j["voice"]]
        parts_dir = root / "work" / "tts" / j["stem"]
        parts_dir.mkdir(parents=True, exist_ok=True)
        parts = []
        for s in j["sentences"]:
            p = _part_path(parts_dir, s, v)
            if not (p.exists() and p.stat().st_size > 0):
                tmp = p.with_suffix(".part")
                tmp.write_bytes(synth_sentence(s, v["voice_type"], v.get("speed", 1.0)))
                tmp.replace(p)
            parts.append(p)
        mp3 = audio_dir / f"{j['stem']}.mp3"
        spans = assemble(parts, v.get("gap", 0.45), mp3)
        lib.write_json(audio_dir / f"{j['stem']}.json", {"stem": j["stem"], "duration": lib.ffprobe_duration(mp3),
                                                         "sentences": j["sentences"], "spans": spans,
                                                         "voice_type": v["voice_type"], "speed": v.get("speed", 1.0)})
        print(f"✓ {j['stem']}（{len(parts)} 句）")


def audition(root: Path = lib.ROOT, candidates: dict | None = None) -> dict:
    """每个角色合成一句样音到 review/试听/<角色>_<音色>.mp3。candidates={角色: [音色, …]}，不给时用 VOICES 里的音色。
    返回音频与之前某个候选完全相同的项 {重复者: 原件}（音色不存在时接口会换成默认声音）。"""
    import hashlib
    if candidates is None:
        sys.path.insert(0, str(root / "data"))
        import script_src
        candidates = {who: [v["voice_type"]] for who, v in script_src.VOICES.items()}
    samples = {"zh": "比如一批钢材，报价每吨六百八十美元，FOB 上海。",
               "en": "We can offer six hundred eighty US dollars per ton, FOB Shanghai."}
    out = root / "review" / "试听"
    out.mkdir(parents=True, exist_ok=True)
    seen, dup = {}, {}
    for who, voices in candidates.items():
        text = samples["zh" if who == "teacher" else "en"]
        for v in voices:
            data = synth_sentence(text, v, 1.0)
            name = f"{who}_{v}"
            (out / f"{name}.mp3").write_bytes(data)
            h = hashlib.sha256(data).hexdigest()
            if h in seen:
                dup[name] = seen[h]
            seen.setdefault(h, name)
            print(f"✓ {name}" + (f"（与 {dup[name]} 完全相同）" if name in dup else ""))
    return dup


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("voice")
    p.add_argument("text")
    r = sub.add_parser("run")
    r.add_argument("--unit")
    r.add_argument("--force", action="store_true")
    r.add_argument("--go", action="store_true", help="真正发请求（会产生费用）；不加只列清单")
    sub.add_parser("audition")
    a = ap.parse_args(argv)
    if a.cmd == "probe":
        out = lib.WORK / f"probe_{a.voice}.mp3"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(synth_sentence(a.text, a.voice, 1.0))
        print(f"✓ {out}（{lib.ffprobe_duration(out):.2f} 秒）")
    elif a.cmd == "run":
        run(unit=a.unit, force=a.force, go=a.go)
    else:
        audition()


if __name__ == "__main__":
    main()
