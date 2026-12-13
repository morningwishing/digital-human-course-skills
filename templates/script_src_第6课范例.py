"""外贸示范课 · 讲稿唯一源。

tools/build_data.py 读取本文件，生成 cues.json、配音任务、数字人任务、配图清单、题库和 review/SCRIPT.md。
改讲稿只改这里。构建器 U、L 的用法见 tools/course.py。
术语定义以国际商会《国际贸易术语解释通则 2020》（Incoterms 2020）为准，讲法和例子为原创。
"""
from course import U, L

COURSE = dict(title="外贸新人入门", title_en="Foreign Trade Starter", brand="若木书舟")
DIALOGUE_MOD = "m3"   # 情景对话所在模块，重听区间按它计算

# 声音：火山豆包语音合成的音色，任务 13 试听后定稿
VOICES = {
    "teacher": dict(voice_type="zh_female_vv_uranus_bigtts", speed=1.0, gap=0.45),
    "lin": dict(voice_type="zh_male_yangguangqingnian_uranus_bigtts", speed=1.0, gap=0.35),
    "carter": dict(voice_type="en_male_tim_uranus_bigtts", speed=1.0, gap=0.35),
}

CAST = {
    "teacher": dict(zh="讲师", en="Coach", avatar_img=None, name="乐欣", role="外贸业务讲师"),
    "lin": dict(zh="小林", en="Lin", avatar_img="CAST-lin"),
    "carter": dict(zh="卡特先生", en="Mr. Carter", avatar_img="CAST-carter"),
}

IMAGES = {
    "CAST-lin": "定妆：小林，二十多岁的中国外贸业务员，白衬衫，短发，干练友好，半身正面",
    "CAST-carter": "定妆：Tom Carter，四十多岁的欧洲建材采购经理，深色西装，沉稳和气，半身正面",
    "IMG-1-a": "小林坐在办公桌前看电脑邮箱，屏幕上是一封新邮件，旁边放着瓷砖样板",
    "IMG-1-b": "情景：小林戴耳机和卡特先生视频通话，桌上摆着几块抛光瓷砖",
    "IMG-1-c": "特写：几块浅灰色 600×600 抛光瓷砖样板整齐排列",
    "IMG-2-a": "上海港码头，龙门吊正在把集装箱和钢卷吊上货轮",
    "IMG-2-b": "情景：小林在办公室打电话报价，电脑屏幕上是一张报价单",
    "IMG-2-c": "特写：仓库里一排排捆扎好的钢卷",
    "IMG-3-a": "示意插画：一边是钱袋，一边是货箱，中间是天平，表现钱和货谁先走",
    "IMG-3-b": "情景：服装工厂车间，小林和卡特先生站在一排衬衫样品前交谈",
    "IMG-3-c": "特写：打包好的衬衫纸箱堆在仓库门口，等待出货",
}


# ===== 以下为第 6 课完整讲稿，可整段复制改写成新课 =====
u2 = U("2", 6, "报价与贸易术语：EXW、FOB、CIF", "Quotes & trade terms: EXW, FOB, CIF",
       recap=[["EXW：工厂交货，之后全归买方", "EXW: the buyer takes over at the factory"],
              ["FOB：装船交货，风险装船转移", "FOB: risk passes once on board"],
              ["CIF：卖方付运费和保险，风险仍在装船时转移", "CIF: seller pays freight & insurance; risk still passes on board"]])
u2.m("m0", "业务场景", "The Case")
u2.av(["大家好。", "同一批钢材，客户问价时可以有三个不同的价格。今天就来搞清楚为什么。"],
      ["Hello, everyone.", "The same steel can have three different prices. Today we find out why."])
u2.m("m1", "核心知识", "Key Concepts")
u2.vo(["贸易术语，就是买卖双方约定：谁付哪一段运费，风险在哪里交接。", "现在通用的，是国际商会的二零二零版规则。"],
      ["A trade term says who pays which part of the freight, and where the risk changes hands.",
       "Today we use the ICC's Incoterms 2020."],
      L("callout", zh="贸易术语：谁付运费，风险在哪交接", en="Incoterms: who pays, where risk passes"), img=["IMG-2-a"])
u2.vo(["第一个，EXW，工厂交货。", "卖方在自己工厂把货备好，就算交货了。", "之后的提货、出口报关、运费和风险，全部由买方负责。"],
      ["First, EXW, Ex Works.", "The seller just has the goods ready at its own factory.",
       "Pickup, export clearance, freight and risk are all on the buyer."],
      L("term", abbr="EXW", zh="工厂交货", en="Ex Works", risk="卖方工厂"))
u2.vo(["第二个，FOB，装运港船上交货。", "卖方把货运到港口，办好出口报关，装上买方指定的船。",
       "货一装上船，风险就转移给买方，海运费和保险也由买方负责。"],
      ["Second, FOB, Free On Board.", "The seller takes the goods to the port, clears export, and loads them on the buyer's ship.",
       "Once on board, the risk passes to the buyer, who pays the sea freight and insurance."],
      L("term", abbr="FOB", zh="装运港船上交货", en="Free On Board", risk="装运港装上船"))
u2.vo(["第三个，CIF，成本加保险费加运费。", "卖方除了装船，还要付到目的港的海运费，并且买好保险。",
       "但要注意：风险和 FOB 一样，在装运港装上船时就转移了。"],
      ["Third, CIF, Cost, Insurance and Freight.", "Besides loading, the seller pays sea freight to the destination port and buys insurance.",
       "But note: just like FOB, the risk passes once the goods are on board at the port of shipment."],
      L("term", abbr="CIF", zh="成本加保险费加运费", en="Cost, Insurance and Freight", risk="仍是装运港装上船"))
u2.vo(["很多新人会搞错：CIF 下，卖方把运费付到了目的港。", "但风险并没有跟着运到目的港。付钱到哪里，和风险在哪里转移，是两回事。"],
      ["A common mistake: under CIF, the seller pays freight all the way to the destination.",
       "But the risk doesn't travel with it. Who pays and where risk passes are two different things."],
      L("compare", left=["运费", "CIF：卖方付到目的港"], right=["风险", "CIF：装运港装船即转移"]))
u2.vo(["报价一定要把术语和地点写在一起，比如：每吨六百八十美元，FOB 上海。", "或者：每吨七百二十美元，CIF 汉堡。"],
      ["Always put the term and the place together, like: 680 US dollars per ton, FOB Shanghai.",
       "Or: 720 US dollars per ton, CIF Hamburg."],
      L("examples", rows=[["USD 680 per ton, FOB Shanghai", "每吨 680 美元，上海港装船交货"],
                          ["USD 720 per ton, CIF Hamburg", "每吨 720 美元，含到汉堡的运费和保险"]]),
      img=["IMG-2-c"])
u2.q("2-q1", "choice", {"zh": "买方想自己订船，但希望卖方办出口报关并把货装上船，应该用哪个术语？",
                        "en": "The buyer books the ship but wants the seller to clear export and load the goods. Which term?"},
     [("A", "EXW"), ("B", "FOB"), ("C", "CIF")], "B",
     {"zh": "FOB：卖方报关并装船，买方订船付运费。", "en": "FOB: the seller clears export and loads; the buyer books and pays the ship."})
u2.q("2-q2", "match", {"zh": "把术语和卖方要做到的那一步连起来。", "en": "Match each term with how far the seller goes."},
     [("EXW", "在自己工厂备好货"), ("FOB", "装上船"), ("CIF", "装上船，并付运费和保险到目的港")],
     {"EXW": "在自己工厂备好货", "FOB": "装上船", "CIF": "装上船，并付运费和保险到目的港"},
     {"zh": "三个术语里，卖方的义务一个比一个多；但 FOB 和 CIF 的风险都在装船时转移。",
      "en": "The seller does more under each term, but under both FOB and CIF the risk passes on board."})
u2.quiz(["2-q1", "2-q2"])
u2.m("m3", "实战对话", "Roleplay")
u2.dialogue([("carter", "Lin, can you quote 500 tons of steel coil?", "小林，能给五百吨钢卷报个价吗？"),
             ("lin", "Sure. It's 680 US dollars per ton, FOB Shanghai.", "当然。每吨六百八十美元，FOB 上海。"),
             ("carter", "Could you also give me a CIF Hamburg price?", "能再报一个 CIF 汉堡的价格吗？"),
             ("lin", "CIF Hamburg is 720 dollars per ton, including freight and insurance.", "CIF 汉堡是每吨七百二十美元，含运费和保险。"),
             ("carter", "So with CIF, you carry the risk until Hamburg?", "那用 CIF 的话，到汉堡之前风险都由你们承担？"),
             ("lin", "No, the risk passes to you once the goods are on board in Shanghai.", "不是的，货在上海装上船，风险就转给您了。")],
            img="IMG-2-b",
            intro_say=["卡特先生这次要采购钢卷，小林正在报价。", "注意听：CIF 汉堡的价格是多少？"],
            intro_en=["This time Mr. Carter is buying steel coil, and Lin is quoting.", "Listen: what is the CIF Hamburg price?"])
u2.q("2-q3", "choice", {"zh": "CIF 汉堡的价格是多少？", "en": "What is the CIF Hamburg price?"},
     [("A", "每吨 680 美元 / USD 680 per ton"), ("B", "每吨 720 美元 / USD 720 per ton"), ("C", "每吨 500 美元 / USD 500 per ton")], "B",
     {"zh": "CIF 汉堡是每吨 720 美元，比 FOB 多出了运费和保险。", "en": "CIF Hamburg is USD 720, freight and insurance included."})
u2.q("2-q4", "choice", {"zh": "按小林的说法，CIF 下风险在哪里转移？", "en": "According to Lin, where does the risk pass under CIF?"},
     [("A", "到达汉堡港时 / On arrival in Hamburg"), ("B", "在上海装上船时 / On board in Shanghai")], "B",
     {"zh": "CIF 的风险和 FOB 一样，在装运港装船时转移。", "en": "As with FOB, CIF risk passes on board at the port of shipment."})
u2.quiz(["2-q3", "2-q4"], replay=True)
u2.review()
u2.m("m9", "行动清单", "Action Checklist")
u2.av(["记住一句话：运费付到哪里，不等于风险转到哪里。", "下一课，我们来看怎么把货款安全地收回来。"],
      ["Remember: where the freight is paid to is not where the risk passes.", "Next lesson: how to get paid safely."])

UNITS = [u2]

