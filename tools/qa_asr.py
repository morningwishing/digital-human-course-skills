"""听写对稿：中文走火山豆包语音识别（极速版），英文走本地 faster-whisper large-v3。

用法：python tools/qa_asr.py <课时>
产物：review/质检_<课时>.md，每条 cue 一行：错率、缺失术语（⚠ 标出）。
"""
from __future__ import annotations

import base64
import re
import subprocess
import sys
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

ASR_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash"
THRESHOLD = {"zh": 0.10, "en": 0.12}
TERMS = ["EXW", "FOB", "CIF", "CFR", "DDP", "T/T", "L/C", "D/P", "B/L", "MOQ", "PI"]
_PUNCT = re.compile(r"[\s，。！？、：；“”‘’（）《》,.!?:;\"'()\-—…/]")


def terms_in(text: str) -> list[str]:
    """参考讲稿里出现了哪些术语（按整词匹配，避免把 PI 认成 PIN）。"""
    return [t for t in TERMS if re.search(rf"(?<![A-Za-z]){re.escape(t)}(?![A-Za-z])", text)]


def _term_tokens(text: str) -> tuple[set[str], list[str]]:
    """把听写结果拆成“词”：普通单词按连续字母分词；逐个读出的单字母（F O B、T/T、P.I.）合并成“字母串”。
    返回（整词集合，字母串列表）。"""
    s = text.upper()
    runs = []

    def merge(m):
        r = re.sub(r"[^A-Z]", "", m.group(0))
        runs.append(r)
        return " " + r + " "
    s = re.sub(r"(?<![A-Z])[A-Z](?:[\s/.\-]+[A-Z](?![A-Z]))+", merge, s)
    return set(re.findall(r"[A-Z]+", s)), runs


def check_terms(text: str, terms: list[str]) -> dict[str, bool]:
    """术语必须作为完整的词出现（shipping 里的 pi、specific 里的 cif 不算）；
    逐字母连读的字母串里出现也算（“E X W F O B”同时读出了 EXW 和 FOB）。"""
    toks, runs = _term_tokens(text)
    out = {}
    for t in terms:
        k = re.sub(r"[^A-Z]", "", t.upper())
        out[t] = k in toks or any(k in r for r in runs)
    return out


_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
        "seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _num_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _num_words(n % 100))
    if n < 1_000_000:
        return _num_words(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + _num_words(n % 1000))
    return str(n)


# 听写的同音写法 / 英美拼法：两边都换成同一个写法再比，不算读错
EN_VARIANTS = {"lynn": "lin", "gray": "grey", "color": "colour", "meter": "metre", "meters": "metres",
               "center": "centre", "license": "licence", "catalog": "catalogue"}


def _en_words(s: str) -> list[str]:
    s = re.sub(r"\d[\d,]*", lambda m: _num_words(int(m.group().replace(",", ""))), s.lower())
    s = s.replace(" and ", " ")
    s = re.sub(r"\b([a-z])/([a-z])\b", r"\1\2", s)          # T/T、L/C、D/P、B/L：识别常写成 TT、LC
    s = s.replace("pro forma", "proforma")
    return [EN_VARIANTS.get(w, w) for w in re.split(r"[^a-z']+", s) if w]


def _lev(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def score(ref: str, hyp: str, lang: str) -> float:
    """中文算字错率（忽略标点空格），英文算词错率（数字转成单词再比）。"""
    if lang == "en":
        r, h = _en_words(ref), _en_words(hyp)
    else:
        r, h = list(_PUNCT.sub("", ref).upper()), list(_PUNCT.sub("", hyp).upper())
    return _lev(r, h) / max(len(r), 1)


def _volc(path: Path) -> list[dict]:
    mp3 = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-b:a", "48k",
                          "-f", "mp3", "-"], capture_output=True, check=True).stdout
    key = lib.env("VOLC_API_KEY")
    body = {"user": {"uid": "course-pipeline"}, "audio": {"data": base64.b64encode(mp3).decode(), "format": "mp3"},
            "request": {"model_name": "bigmodel", "enable_itn": False, "enable_punc": True, "show_utterances": True}}
    r = requests.post(ASR_URL, json=body, timeout=180, headers={
        "Content-Type": "application/json", "x-api-key": key, "X-Api-Resource-Id": lib.env("VOLC_ASR_RESOURCE_ID"),
        "X-Api-Request-Id": str(uuid.uuid4()), "X-Api-Sequence": "-1"})
    if r.status_code != 200:
        raise RuntimeError(f"识别请求失败 HTTP {r.status_code}：{r.text[:200].replace(key, '***')}")
    res = r.json()["result"]
    return [{"start": u["start_time"] / 1000, "end": u["end_time"] / 1000, "text": u["text"]}
            for u in res.get("utterances", [])] or [{"start": 0, "end": 0, "text": res.get("text", "")}]


_whisper = None


def _whisper_en(path: Path) -> list[dict]:
    global _whisper
    if _whisper is None:
        from faster_whisper import WhisperModel
        _whisper = WhisperModel("large-v3", device="cpu", compute_type="int8", local_files_only=True)
    segs, _ = _whisper.transcribe(str(path), language="en", beam_size=5)
    return [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segs]


def transcribe(path: Path, lang: str) -> list[dict]:
    return _whisper_en(Path(path)) if lang == "en" else _volc(Path(path))


def report(unit: str, root: Path = lib.ROOT) -> Path:
    cues = lib.read_json(root / "units" / unit / "prod" / "cues.json")["cues"]
    rows, bad = [], 0
    for c in cues:
        if not c.get("audio"):
            continue
        ref = " ".join(c["en"] if c["lang"] == "en" else c["zh"])
        hyp = " ".join(s["text"] for s in transcribe(root / "shared" / "audio" / f"{c['audio'][0]}.mp3", c["lang"]))
        err = score(ref, hyp, c["lang"])
        missing = [t for t, ok in check_terms(hyp, terms_in(ref)).items() if not ok]
        flag = err > THRESHOLD[c["lang"]] or bool(missing)
        bad += flag
        rows.append(f"| {c['id']} | {c['lang']} | {err:.1%} | {'、'.join(missing) or '—'} | {'⚠' if flag else '✓'} | "
                    f"{ref} | {hyp} |")
    out = root / "review" / f"质检_{unit}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join([f"# 听写质检 · 课时 {unit}", "",
                              f"阈值：中文字错率 {THRESHOLD['zh']:.0%}，英文词错率 {THRESHOLD['en']:.0%}；术语必须全部读出。"
                              f"共 {len(rows)} 段，⚠ {bad} 段。", "",
                              "| cue | 语言 | 错率 | 缺失术语 | 结果 | 讲稿 | 听写 |", "|---|---|---|---|---|---|---|", *rows]) + "\n",
                   encoding="utf-8")
    return out


if __name__ == "__main__":
    p = report(sys.argv[1])
    print(p.read_text(encoding="utf-8").splitlines()[2])
