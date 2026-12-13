"""日语、韩语配音试听：候选音色各合成同一句讲稿，用本地 faster-whisper 听写核对（识别出的语言、与原文的相似度）。

用法：python tools/voice_audition.py            合成 + 听写，产出 review/试听/日韩音色/*.mp3 与 试听清单.md
每次调用火山语音合成只合成两句短句，费用可忽略；已合成过的不重复请求。
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
from volc_tts import URL, SAMPLE_RATE, parse_audio  # noqa: E402

OUT = lib.ROOT / "review" / "试听" / "日韩音色"
TEXT = {
    "ja": "1 つ目は EXW、工場渡しです。売り手は自社工場で商品を用意すれば、引き渡し完了です。",
    "ko": "첫 번째, EXW, 공장 인도입니다. 판매자는 자기 공장에서 물건을 준비하면 인도가 끝납니다.",
}
# 候选音色（火山豆包语音合成 2.0 账号下可用的女声为主，与中文讲师乐欣的女声形象一致）
VOICES = {
    "zh_female_vv_uranus_bigtts": "Vivi 2.0（现中文/英文讲师音色）",
    "saturn_zh_female_cancan_tob": "灿灿",
    "saturn_zh_female_keainvsheng_tob": "可爱女生",
    "saturn_zh_female_tiaopigongzhu_tob": "调皮公主",
    "zh_female_xiaohe_uranus_bigtts": "小何 2.0",
    "saturn_zh_male_shuanglangshaonian_tob": "爽朗少年（男声，对照）",
}


def synth(voice: str, text: str, lang: str | None) -> bytes:
    key = lib.env("VOLC_API_KEY")
    rp = {"text": text, "speaker": voice, "audio_params": {"format": "mp3", "sample_rate": SAMPLE_RATE}}
    if lang:
        rp["additions"] = json.dumps({"explicit_language": lang})
    r = requests.post(URL, timeout=60, stream=True, json={"user": {"uid": "course-pipeline"}, "req_params": rp},
                      headers={"X-Api-Key": key, "X-Api-Resource-Id": lib.env("VOLC_TTS_RESOURCE_ID"),
                               "X-Api-Request-Id": str(uuid.uuid4()), "Content-Type": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}：{r.text[:120]}")
    return parse_audio(r.iter_lines())


def norm(s: str) -> str:
    return re.sub(r"[\s、。，,.!?！？：:；;「」“”\"'()（）\-—]", "", s).lower()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    from faster_whisper import WhisperModel
    asr = WhisperModel("large-v3", device="auto", compute_type="auto")
    rows = []
    for lang, text in TEXT.items():
        for v, name in VOICES.items():
            for mode in ("自动", "指定语言"):
                f = OUT / f"{lang}_{v}_{'auto' if mode == '自动' else 'explicit'}.mp3"
                if not f.exists():
                    try:
                        audio = synth(v, text, None if mode == "自动" else lang)
                    except Exception as e:      # noqa: BLE001
                        rows.append((lang, name, mode, "—", "—", f"合成失败：{str(e)[:60]}", ""))
                        continue
                    if not audio:
                        rows.append((lang, name, mode, "—", "—", "接口没有返回音频", ""))
                        continue
                    f.write_bytes(audio)
                segs, info = asr.transcribe(str(f), beam_size=5)
                hyp = "".join(s.text for s in segs).strip()
                sim = difflib.SequenceMatcher(None, norm(text), norm(hyp)).ratio()
                rows.append((lang, name, mode, info.language, f"{sim:.0%}", hyp, f.name))
                print(lang, name, mode, info.language, f"{sim:.0%}", hyp)
    md = ["# 日语、韩语配音试听清单", "", "相似度 = 语音识别转回的文字与原文的相同程度（越接近 100% 发音越准）；识别语言应为 ja / ko。", ""]
    for lang in TEXT:
        md += [f"## {'日语' if lang == 'ja' else '韩语'}　原文：{TEXT[lang]}", "", "| 音色 | 方式 | 识别语言 | 相似度 | 识别出的文字 | 试听文件 |", "|---|---|---|---|---|---|"]
        md += [f"| {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {r[6]} |" for r in rows if r[0] == lang]
        md.append("")
    (OUT / "试听清单.md").write_text("\n".join(md), encoding="utf-8")
    print("已写", OUT / "试听清单.md")


if __name__ == "__main__":
    main()
