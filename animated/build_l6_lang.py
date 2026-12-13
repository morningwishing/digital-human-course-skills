# -*- coding: utf-8 -*-
"""第 6 课日语版、韩语版工程：从中文版 l6-full 生成 l6-ja / l6-ko。

与英文版（build_l6_en.py）不同：日韩版保留“主行 + 英文小字”的双语写法（主行换成日、韩文，英文小字照留，
对学外贸的人有用）；通话记录里英文原句下面的中文释义换成日、韩译文（取 player/i18n/content.json，与字幕同一份）。
字体：日语用思源黑体/宋体 JP，韩语用思源黑体/宋体 KR（assets/fonts，OFL 许可）。

用法：python animated/build_l6_lang.py ja|ko
声音：L6_LANG=ja python animated/build_audio_l6.py（人声轨来自 l6_voice.py ja）
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "l6-full"

JA = {
    "第 6 课 · 01 业务场景 THE CASE": "第 6 課 · 01 ケース THE CASE",
    "外贸新人入门 · 第 6 课 报价与贸易术语": "第 6 課 見積もりと貿易条件",
    "报价与贸易术语": "見積もりと貿易条件",
    "同一批钢材": "同じ鋼材",
    "EXW 价": "EXW 価格", "FOB 价": "FOB 価格", "CIF 价": "CIF 価格",
    "为什么不一样？": "なぜ違う？",
    "主讲 · 外贸业务讲师": "講師 · 貿易営業",
    "AI 数字人": "AI アバター",
    "思妍": "思妍",
    "01 业务场景": "01 ケース", "02 核心知识": "02 キーポイント", "03 实战对话": "03 ロールプレイ", "04 行动清单": "04 アクション",
    "贸易术语 · INCOTERMS": "貿易条件 · INCOTERMS",
    "买卖双方的一份约定": "売り手と買い手の取り決め",
    "谁付哪一段运费": "運賃のどの区間を誰が払うか",
    "风险在哪里交接": "リスクがどこで移るか",
    "国际商会": "国際商業会議所",
    "海运费 + 保险 · 卖方付到目的港": "海上運賃 + 保険 · 売り手が仕向港まで負担",
    "装上船 · 风险转移": "船積み · リスク移転",
    "上海港 · 装船": "上海港 · 船積み",
    "上海 · 装上船": "上海 · 船積み",
    "汉堡港": "ハンブルク港",
    "EXW 交货点": "EXW 引渡し地点",
    "出口报关": "輸出通関",
    "工厂交货，之后全归买方": "工場渡し、その後はすべて買い手",
    "装船交货，风险装船转移": "本船渡し、船積み時にリスク移転",
    "卖方付运费和保险，风险仍在装船时转移": "売り手が運賃・保険を負担、リスクは船積み時に移転",
    "工厂交货": "工場渡し",
    "装运港船上交货": "本船渡し",
    "成本 + 保险费 + 运费": "運賃保険料込み",
    "第一个": "1 つ目", "第二个": "2 つ目", "第三个": "3 つ目",
    "卖方负责": "売り手負担", "买方负责": "買い手負担", "风险在谁手里": "リスクの持ち主",
    "运费付到哪里，": "運賃をどこまで払うか",
    "运费付到哪里": "運賃の支払先",
    "风险在哪里转移": "リスクの移転点",
    "风险转到哪里。": "リスクがどこで移るか",
    "不等于": "≠ ",
    "付钱到哪里": "運賃の支払先",
    "报价的写法": "見積もりの書き方",
    "，写在一起": "をセットで書く",
    "价格 +": "価格 +",
    "只写价格：客户不知道是哪一种价": "価格だけ：どの条件の価格か伝わらない",
    "报价一": "見積もり 1", "报价二": "見積もり 2",
    "USD 680 / 吨": "USD 680 / トン", "USD 720 / 吨": "USD 720 / トン",
    "FOB 上海": "FOB 上海",
    "CIF 汉堡的价格是多少？": "CIF ハンブルクの価格は？",
    "CIF 汉堡": "CIF ハンブルク",
    "随堂练习 1 / 2": "クイズ 1 / 2", "随堂练习 2 / 2": "クイズ 2 / 2",
    "买方想自己订船，但希望卖方办出口报关并把货装上船，应该用哪个术语？": "買い手は自分で船を手配したいが、輸出通関と船積みは売り手に任せたい。使うべき条件は？",
    "视频已暂停，在下方作答": "動画は一時停止中。下で回答してください",
    "实战对话 · 钢卷报价": "ロールプレイ · 鋼板コイルの見積もり",
    "卡特先生要采购 500 吨钢卷，小林正在报价": "カーターさんが鋼板コイル 500 トンを購入予定。リンが見積もり中",
    "实战对话": "ロールプレイ",
    "注意听": "聞きどころ",
    "只听 · Listen only": "聞くだけ · Listen only",
    "卡特先生": "カーターさん", "汉堡采购商": "ハンブルクのバイヤー",
    "上海外贸业务员": "上海の貿易営業", "小林": "リン",
    "再看一遍对话 · 通话记录": "もう一度会話を · 通話記録",
    "行动清单": "アクションリスト",
    "记住一句话": "覚えておこう",
    "下一课：付款方式与收款风险": "次回：支払条件と回収リスク",
    "核心知识": "キーポイント",
    "海运费": "海上運賃", "保险": "保険", "提货": "引き取り", "放行": "許可",
    "买方": "買い手", "工厂": "工場", "汉堡": "ハンブルク",
    "术语": "条件", "地点": "場所", "运费": "運賃", "风险": "リスク",
}
KO = {
    "第 6 课 · 01 业务场景 THE CASE": "6강 · 01 상황 THE CASE",
    "外贸新人入门 · 第 6 课 报价与贸易术语": "6강 견적과 무역 조건",
    "报价与贸易术语": "견적과 무역 조건",
    "同一批钢材": "같은 강재",
    "EXW 价": "EXW 가격", "FOB 价": "FOB 가격", "CIF 价": "CIF 가격",
    "为什么不一样？": "왜 다를까?",
    "主讲 · 外贸业务讲师": "강사 · 무역 영업",
    "AI 数字人": "AI 아바타",
    "思妍": "스옌",
    "01 业务场景": "01 상황", "02 核心知识": "02 핵심 개념", "03 实战对话": "03 실전 대화", "04 行动清单": "04 실행 목록",
    "贸易术语 · INCOTERMS": "무역 조건 · INCOTERMS",
    "买卖双方的一份约定": "판매자와 바이어의 약속",
    "谁付哪一段运费": "운임의 어느 구간을 누가 내나",
    "风险在哪里交接": "위험은 어디서 넘어가나",
    "国际商会": "국제상업회의소",
    "海运费 + 保险 · 卖方付到目的港": "해상 운임 + 보험 · 판매자가 도착항까지 부담",
    "装上船 · 风险转移": "선적 · 위험 이전",
    "上海港 · 装船": "상하이항 · 선적",
    "上海 · 装上船": "상하이 · 선적",
    "汉堡港": "함부르크항",
    "EXW 交货点": "EXW 인도 지점",
    "出口报关": "수출 통관",
    "工厂交货，之后全归买方": "공장 인도, 그 뒤는 모두 바이어",
    "装船交货，风险装船转移": "본선 인도, 선적 시 위험 이전",
    "卖方付运费和保险，风险仍在装船时转移": "판매자가 운임·보험 부담, 위험은 선적 시 이전",
    "工厂交货": "공장 인도",
    "装运港船上交货": "본선 인도",
    "成本 + 保险费 + 运费": "운임·보험료 포함",
    "第一个": "첫 번째", "第二个": "두 번째", "第三个": "세 번째",
    "卖方负责": "판매자 부담", "买方负责": "바이어 부담", "风险在谁手里": "위험은 누구에게",
    "运费付到哪里，": "운임을 어디까지 내는가",
    "运费付到哪里": "운임을 내는 곳",
    "风险在哪里转移": "위험이 넘어가는 곳",
    "风险转到哪里。": "위험이 어디서 넘어가는가",
    "不等于": "≠ ",
    "付钱到哪里": "운임을 내는 곳",
    "报价的写法": "견적 쓰는 법",
    "，写在一起": "을 함께 쓰기",
    "价格 +": "가격 +",
    "只写价格：客户不知道是哪一种价": "가격만 쓰면: 어떤 조건의 가격인지 모름",
    "报价一": "견적 1", "报价二": "견적 2",
    "USD 680 / 吨": "USD 680 / 톤", "USD 720 / 吨": "USD 720 / 톤",
    "FOB 上海": "FOB 상하이",
    "CIF 汉堡的价格是多少？": "CIF 함부르크 가격은?",
    "CIF 汉堡": "CIF 함부르크",
    "随堂练习 1 / 2": "퀴즈 1 / 2", "随堂练习 2 / 2": "퀴즈 2 / 2",
    "买方想自己订船，但希望卖方办出口报关并把货装上船，应该用哪个术语？": "바이어는 배를 직접 잡되, 수출 통관과 선적은 판매자가 해 주길 원합니다. 어떤 조건을 쓸까요?",
    "视频已暂停，在下方作答": "영상이 멈췄습니다. 아래에서 답하세요",
    "实战对话 · 钢卷报价": "실전 대화 · 강판 코일 견적",
    "卡特先生要采购 500 吨钢卷，小林正在报价": "카터 씨가 강판 코일 500톤을 사려 하고, 린이 견적 중",
    "实战对话": "실전 대화",
    "注意听": "잘 들어 보세요",
    "只听 · Listen only": "듣기만 · Listen only",
    "卡特先生": "카터 씨", "汉堡采购商": "함부르크 바이어",
    "上海外贸业务员": "상하이 무역 영업", "小林": "린",
    "再看一遍对话 · 通话记录": "대화 다시 보기 · 통화 기록",
    "行动清单": "실행 목록",
    "记住一句话": "기억하세요",
    "下一课：付款方式与收款风险": "다음 강의: 결제 조건과 회수 위험",
    "核心知识": "핵심 개념",
    "海运费": "해상 운임", "保险": "보험", "提货": "픽업", "放行": "통관",
    "买方": "바이어", "工厂": "공장", "汉堡": "함부르크",
    "术语": "조건", "地点": "장소", "运费": "운임", "风险": "위험",
    "\"保\"": "\"보\"",
}
FONTS = {"ja": ("NotoSerifJP", "NotoSansJP"), "ko": ("NotoSerifKR", "NotoSansKR")}
CSS = {
    "ja": ".ticket .r b { white-space:nowrap; font-size:56px; } #s1 .big-serif { white-space:nowrap; font-size:84px; } .ptag { flex:none; white-space:nowrap; } #s10 h2 { font-size:64px; } #s10 li span { font-size:26px; }",
    "ko": ".ticket .r b { white-space:nowrap; font-size:56px; } #s1 .big-serif { white-space:nowrap; font-size:84px; } .ptag { flex:none; white-space:nowrap; } #s10 h2 { font-size:62px; } #s10 li span { font-size:26px; } .card .zh { font-size:54px; }",
}


def subset(out: Path, lang: str) -> None:
    from fontTools import subset as fs
    html = (out / "index.html").read_text(encoding="utf-8")
    chars = "".join(sorted(set(html))) + "，。：；、·“”≠+-—0123456789/?？%<>"
    serif, sans = FONTS[lang]
    for name, f in {"serif-700": f"{serif}-Bold.otf", "serif-400": f"{serif}-Regular.otf", "sans-700": f"{sans}-Bold.otf", "sans-400": f"{sans}-Regular.otf"}.items():
        o = fs.Options(); o.flavor = "woff2"; o.layout_features = ["*"]
        font = fs.load_font(str(ROOT / "assets" / "fonts" / f), o)
        s = fs.Subsetter(o); s.populate(text=chars); s.subset(font)
        fs.save_font(font, str(out / "assets" / "fonts" / f"{name}.woff2"), o)


def build(lang: str) -> Path:
    out = HERE / f"l6-{lang}"
    for sub in ("index.html", "assets/fonts", "assets/img", "assets/vendor", "assets/grain.png", "assets/ghost.png"):
        t = out / sub
        if t.is_dir():
            shutil.rmtree(t)
        elif t.exists():
            t.unlink()
    out.mkdir(parents=True, exist_ok=True)
    for f in ("hyperframes.json", "package.json"):
        shutil.copy2(SRC / f, out / f)
    for sub in ("assets/fonts", "assets/img", "assets/vendor"):
        shutil.copytree(SRC / sub, out / sub)
    for f in ("assets/grain.png", "assets/ghost.png"):
        if (SRC / f).exists():
            shutil.copy2(SRC / f, out / f)
    if not (out / "assets" / "clips").exists():            # 蝉镜按本语言配音重做口型前，暂用中文口型原片
        shutil.copytree(SRC / "assets" / "clips", out / "assets" / "clips")
    table = dict(JA if lang == "ja" else KO)
    tr = json.loads((ROOT / "player" / "i18n" / "content.json").read_text(encoding="utf-8"))
    s = (SRC / "index.html").read_text(encoding="utf-8")
    for z, v in tr.items():                                  # 通话记录的中文释义：用字幕同一份译文
        if f'<p class="zh">{z}</p>' in s and v.get(lang):
            s = s.replace(f'<p class="zh">{z}</p>', f'<p class="zh">{v[lang]}</p>')
    s = s.replace('<html lang="zh"', f'<html lang="{lang}"')
    for zh in sorted(table, key=len, reverse=True):
        s = s.replace(zh, table[zh])
    s = s.replace("</head>", f"<style>/* {lang} 版：文字长度不同，个别字号调整 */\n{CSS[lang]}\n</style>\n</head>", 1)
    (out / "index.html").write_text(s, encoding="utf-8")
    subset(out, lang)
    src_nodes = set(re.findall(r">([^<>]*[一-鿿][^<>]*)<", re.sub(r"<script.*?</script>", "", (SRC / "index.html").read_text(encoding="utf-8"), flags=re.S)))
    out_nodes = set(re.findall(r">([^<>]*[一-鿿][^<>]*)<", re.sub(r"<script.*?</script>", "", s, flags=re.S)))
    left = sorted(n.strip() for n in src_nodes & out_nodes if n.strip() not in ("若木书舟", "FOB 上海"))     # 原样没被替换的中文文字
    print("已生成", out / "index.html", "｜可能漏译的汉字串：", "、".join(left[:30]) if left else "无")
    return out


if __name__ == "__main__":
    build(sys.argv[1])
