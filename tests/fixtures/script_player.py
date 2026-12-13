"""播放器端到端夹具：两个课时。T-1 覆盖讲解小测、连线题、对话只听 + 重听小测、对话回顾、小结；T-2 只用来测"下一课"。"""
from course import U, L

COURSE = dict(title="外贸新人入门", title_en="Foreign Trade Starter", brand="示范品牌",
              intro="测试课程简介。", intro_en="Fixture course.")
DIALOGUE_MOD = "m3"
VOICES = {"teacher": dict(voice_type="t", speed=1.0, gap=0.4),
          "lin": dict(voice_type="l", speed=1.0, gap=0.3),
          "carter": dict(voice_type="c", speed=1.0, gap=0.3)}
CAST = {"teacher": dict(zh="讲师", en="Coach", avatar_img=None),
        "lin": dict(zh="小林", en="Lin", avatar_img=None),
        "carter": dict(zh="卡特先生", en="Mr. Carter", avatar_img=None)}
IMAGES = {"IMG-T": "报价场景"}

u = U("T-1", 1, "报价入门", "Quoting basics", recap=[["FOB：装船交货", "FOB: free on board"],
                                                  ["CIF：卖方付运费和保险", "CIF: seller pays freight & insurance"]])
u.m("m0", "业务场景", "The Case")
u.vo(["大家好，今天学报价。"], ["Hi, today we learn quoting."], L("callout", zh="报价", en="Quoting"))
u.m("m1", "核心知识", "Key Concepts")
u.vo(["FOB 的意思是装船交货。", "风险在装船时转移。"], ["FOB means free on board.", "Risk passes on loading."],
     L("term", abbr="FOB", zh="装运港船上交货", en="Free On Board"))
u.q("T-1-q1", "choice", {"zh": "FOB 的风险何时转移？", "en": "When does risk pass under FOB?"},
    [("A", "装船时 / On board"), ("B", "到港时 / On arrival"), ("C", "出厂时 / At the factory")], "A",
    {"zh": "装船时转移。", "en": "On board."})
u.q("T-1-q2", "match", {"zh": "把术语和含义连起来。", "en": "Match each term with its meaning."},
    [("EXW", "工厂交货"), ("FOB", "装船交货"), ("CIF", "含运费和保险")],
    {"EXW": "工厂交货", "FOB": "装船交货", "CIF": "含运费和保险"},
    {"zh": "全部连对。", "en": "All matched."})
u.quiz(["T-1-q1", "T-1-q2"])
u.m("m3", "实战对话", "Roleplay")
u.dialogue([("carter", "Could you quote FOB Shanghai?", "能报上海 FOB 价吗？"),
            ("lin", "Sure, 680 dollars per ton.", "可以，每吨 680 美元。")],
           img="IMG-T", intro_say=["我们来听一段对话。"], intro_en=["Let's listen to a dialogue."])
u.q("T-1-q3", "choice", {"zh": "小林报的价格是多少？", "en": "What price does Lin quote?"},
    [("A", "每吨 680 美元 / USD 680 per ton"), ("B", "每吨 720 美元 / USD 720 per ton")], "A",
    {"zh": "每吨 680 美元。", "en": "USD 680 per ton."})
u.quiz(["T-1-q3"], replay=True)
u.review()
u.m("m9", "行动清单", "Action Checklist")
u.q("T-1-q4", "choice", {"zh": "CIF 比 FOB 多付了什么？", "en": "What does CIF add to FOB?"},
    [("A", "运费和保险 / Freight & insurance"), ("B", "关税 / Import duty")], "A",
    {"zh": "运费和保险。", "en": "Freight and insurance."})
u.quiz(["T-1-q4"])
u.vo(["今天就到这里。"], ["That's all for today."], L("callout", zh="小结", en="Recap"))

u2 = U("T-2", 2, "付款入门", "Payment basics", recap=[["T/T：电汇", "T/T: telegraphic transfer"]])
u2.m("m0", "业务场景", "The Case")
u2.vo(["第二课。"], ["Lesson two."], L("callout", zh="付款", en="Payment"))
u2.q("T-2-q1", "choice", {"zh": "T/T 是什么？", "en": "What is T/T?"}, [("A", "电汇 / Wire transfer"), ("B", "信用证 / L/C")], "A",
     {"zh": "电汇。", "en": "Wire transfer."})
u2.quiz(["T-2-q1"])
UNITS = [u, u2]
