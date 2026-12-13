"""合成测试夹具：覆盖所有外贸版式。"""
from course import U, L

COURSE = dict(title="外贸新人入门", title_en="Foreign Trade Starter", brand="示范品牌")
DIALOGUE_MOD = "m3"
VOICES = {"teacher": dict(voice_type="t", speed=1.0, gap=0.4), "lin": dict(voice_type="l", speed=1.0, gap=0.3),
          "carter": dict(voice_type="c", speed=1.0, gap=0.3)}
CAST = {"teacher": dict(zh="讲师", en="Coach", avatar_img=None),
        "lin": dict(zh="小林", en="Lin", avatar_img="CAST-lin"),
        "carter": dict(zh="卡特先生", en="Mr. Carter", avatar_img="CAST-carter")}
IMAGES = {"IMG-C-a": "港口", "CAST-lin": "小林", "CAST-carter": "卡特"}

u = U("C-1", 2, "报价与贸易术语", "Quotes & trade terms", recap=[["FOB：装船交货", "FOB: free on board"]])
u.m("m0", "业务场景", "The Case")
u.av(["大家好。"], ["Hi."])
u.m("m1", "核心知识", "Key Concepts")
u.vo(["FOB 是装运港船上交货。"], ["FOB means free on board."], L("term", abbr="FOB", zh="装运港船上交货", en="Free On Board", risk="装船"))
u.vo(["看这封询盘。"], ["Look at this inquiry."], L("inquiry", sender="Mr. Carter", subject="Quote for tiles", body=["Please quote 2,000 sqm.", "Delivery in May."], mark=["2,000 sqm", "May"]))
u.vo(["付款分三步。"], ["Payment has three steps."], L("flow", steps=[["下单", "Order"], ["付定金", "Deposit"], ["发货", "Ship"]]))
u.vo(["对比一下。"], ["Compare."], L("compare", left=["EXW", "工厂交货"], right=["FOB", "装船交货"]))
u.vo(["要点。"], ["Key point."], L("callout", zh="风险转移点", en="Where risk passes"), img=["IMG-C-a"])
u.q("C-1-q1", "choice", {"zh": "选 FOB", "en": "Pick FOB"}, [("A", "FOB"), ("B", "EXW")], "A", {"zh": "对", "en": "Yes"})
u.quiz(["C-1-q1"])
u.m("m3", "实战对话", "Roleplay")
u.dialogue([("carter", "Could you quote FOB?", "能报 FOB 价吗？"), ("lin", "Sure.", "可以。")], img="IMG-C-a",
           intro_say=["听对话。"], intro_en=["Listen."])
u.q("C-1-q2", "choice", {"zh": "谁要报价？", "en": "Who asks?"}, [("A", "Carter"), ("B", "Lin")], "A", {"zh": "卡特", "en": "Carter"})
u.quiz(["C-1-q2"], replay=True)
u.review()
u.m("m9", "行动清单", "Action Checklist")
u.av(["今天学了 FOB。"], ["We learned FOB."])
UNITS = [u]
