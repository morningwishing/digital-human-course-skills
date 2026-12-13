# -*- coding: utf-8 -*-
"""第 6 课英文版工程：从中文版 l6-full 生成 l6-en（画面文字换成英文、隐藏中英双语里的辅助行、英文字体子集）。

用法：python animated/build_l6_en.py      （先跑 build_l6_html.py 生成中文版，再跑本脚本）
声音：L6_LANG=en python animated/build_audio_l6.py（人声轨来自 l6_voice.py en）
讲师画面：蝉镜按英文配音重新对口型后放到 l6-en/assets/clips/（同名替换）；之前暂用中文口型的原片。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from anim_lesson import subset_fonts  # noqa: E402

SRC, OUT = HERE / "l6-full", HERE / "l6-en"

# 中文 → 英文（长的先替换，避免短词误伤长句）
EN = {
    "第 6 课 · 01 业务场景 THE CASE": "LESSON 6 · 01 THE CASE",
    "外贸新人入门 · 第 6 课 报价与贸易术语": "Lesson 6 · Quotes & Trade Terms",
    "报价与贸易术语": "Quotes & Trade Terms",
    "同一批钢材": "Same steel",
    "EXW 价": "EXW price", "FOB 价": "FOB price", "CIF 价": "CIF price",
    "为什么不一样？": "Why different?",
    "主讲 · 外贸业务讲师": "Instructor · Export sales",
    "AI 数字人": "AI avatar",
    "思妍": "Si Yan",
    "01 业务场景": "01 The Case", "02 核心知识": "02 Key Concepts", "03 实战对话": "03 Role-play", "04 行动清单": "04 Action Plan",
    "贸易术语 · INCOTERMS": "TRADE TERMS · INCOTERMS",
    "买卖双方的一份约定": "A deal between buyer and seller",
    "谁付哪一段运费": "Who pays which leg of the freight",
    "风险在哪里交接": "Where the risk changes hands",
    "国际商会": "ICC rules",
    "海运费 + 保险 · 卖方付到目的港": "Freight + insurance · seller pays to destination",
    "装上船 · 风险转移": "Risk passes",
    "上海港 · 装船": "Port of Shanghai",
    "上海 · 装上船": "Shanghai · on board",
    "汉堡港": "Port of Hamburg",
    "EXW 交货点": "EXW handover",
    "出口报关": "Export clearance",
    "工厂交货，之后全归买方": "At the factory; then all on the buyer",
    "装船交货，风险装船转移": "On board; risk passes at loading",
    "卖方付运费和保险，风险仍在装船时转移": "Seller pays freight & insurance; risk still passes at loading",
    "工厂交货": "Ex Works",
    "装运港船上交货": "Free On Board",
    "成本 + 保险费 + 运费": "Cost + Insurance + Freight",
    "第一个": "FIRST", "第二个": "SECOND", "第三个": "THIRD",
    "卖方负责": "Seller pays", "买方负责": "Buyer pays", "风险在谁手里": "Who holds the risk",
    "运费付到哪里，": "Where the freight is paid to",
    "运费付到哪里": "Freight paid to",
    "风险在哪里转移": "Risk passes at",
    "风险转到哪里。": "where the risk passes.",
    "不等于": "is not&nbsp;",
    "付钱到哪里": "Freight paid to",
    "报价的写法": "HOW TO QUOTE",
    "，写在一起": ", always together",
    "价格 +": "Price +",
    "只写价格：客户不知道是哪一种价": "Price only: the buyer can't tell which price it is",
    "报价一": "QUOTE 1", "报价二": "QUOTE 2",
    "USD 680 / 吨": "USD 680 / ton", "USD 720 / 吨": "USD 720 / ton",
    "FOB 上海": "FOB Shanghai",
    "CIF 汉堡的价格是多少？": "What's the CIF Hamburg price?",
    "CIF 汉堡": "CIF Hamburg",
    "随堂练习 1 / 2": "QUIZ 1 / 2", "随堂练习 2 / 2": "QUIZ 2 / 2",
    "买方想自己订船，但希望卖方办出口报关并把货装上船，应该用哪个术语？": "The buyer books the ship but wants the seller to clear export and load the goods. Which term?",
    "视频已暂停，在下方作答": "Video paused — answer below",
    "实战对话 · 钢卷报价": "ROLE-PLAY · STEEL COIL QUOTE",
    "卡特先生要采购 500 吨钢卷，小林正在报价": "Mr. Carter wants 500 tons of steel coil. Lin is quoting.",
    "实战对话": "Role-play",
    "注意听": "LISTEN FOR",
    "只听 · Listen only": "Listen only",
    "卡特先生": "Mr. Carter", "汉堡采购商": "Buyer, Hamburg",
    "上海外贸业务员": "Sales rep, Shanghai", "小林": "Lin",
    "再看一遍对话 · 通话记录": "REPLAY · CALL TRANSCRIPT",
    "行动清单": "Action Plan",
    "记住一句话": "REMEMBER",
    "下一课：付款方式与收款风险": "Next: Payment Terms & Getting Paid",
    "核心知识": "Key Concepts",
    "海运费": "Sea freight",
    "保险": "Insurance",
    "提货": "Pickup",
    "放行": "OK",
    "买方": "Buyer",
    "工厂": "Factory",
    "汉堡": "Hamburg",
    "术语": "term",
    "地点": "place",
    "运费": "Freight",
    "风险": "Risk",
    "\"保\"": "\"I\"",
}

# 英文版：中英双语的辅助行会变成两行重复英文，隐藏；通话记录只留英文原句
CSS = """
<style>
/* 英文版：隐藏中英双语里的辅助行 */
.card .en, small[data-layout-allow-occlusion], .note .zh, .div .t span { display:none !important; }
/* 英文比中文长：缩字号、不折行，避免挤压和重叠 */
#s1 .big-serif { font-size:78px; white-space:nowrap; }
.ptag { flex:none; white-space:nowrap; }
#s2 .h h2 { font-size:62px; }
.card .zh { font-size:44px; }
#s10 h2 { font-size:58px; }
#s10 li b { width:96px; font-size:34px; }
#s10 li span { font-size:26px; }
</style>
</head>"""


def build() -> Path:
    if OUT.exists():
        for sub in ("index.html", "assets/fonts", "assets/img", "assets/vendor", "assets/grain.png", "assets/ghost.png"):
            t = OUT / sub
            if t.is_dir():
                shutil.rmtree(t)
            elif t.exists():
                t.unlink()
    for f in ("hyperframes.json", "package.json"):
        shutil.copy2(SRC / f, OUT / f)
    for sub in ("assets/fonts", "assets/img", "assets/vendor"):
        shutil.copytree(SRC / sub, OUT / sub)
    for f in ("assets/grain.png", "assets/ghost.png"):
        if (SRC / f).exists():
            shutil.copy2(SRC / f, OUT / f)
    clips = OUT / "assets" / "clips"
    if not clips.exists():                       # 蝉镜英文口型到位前，暂用中文口型原片
        shutil.copytree(SRC / "assets" / "clips", clips)
    s = (SRC / "index.html").read_text(encoding="utf-8")
    s = s.replace('<html lang="zh"', '<html lang="en"')
    for zh in sorted(EN, key=len, reverse=True):
        s = s.replace(zh, EN[zh])
    s = s.replace("</head>", CSS, 1)
    (OUT / "index.html").write_text(s, encoding="utf-8")
    subset_fonts(OUT)
    import re
    left = sorted({m for m in re.findall(r"[一-鿿][一-鿿，：、 ·]*", re.sub(r"//[^\n]*|/\*.*?\*/", "", s, flags=re.S))})
    print("已生成", OUT / "index.html")
    if left:
        print("仍有中文（检查是否漏译）：", "、".join(left[:40]))
    return OUT


if __name__ == "__main__":
    build()
