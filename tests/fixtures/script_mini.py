"""测试夹具：一个最小课时，覆盖 AV / VO / 对话 / 小测。"""
from course import U, L

COURSE = dict(title="外贸新人入门", title_en="Foreign Trade Starter", brand="示范品牌")
DIALOGUE_MOD = "m3"
VOICES = {"teacher": dict(voice_type="zh_female_demo", speed=1.0, gap=0.4),
          "lin": dict(voice_type="en_male_demo", speed=1.0, gap=0.3),
          "carter": dict(voice_type="en_male_demo2", speed=1.0, gap=0.3)}
CAST = {"teacher": dict(zh="讲师", en="Coach", avatar_img=None),
        "lin": dict(zh="小林", en="Lin", avatar_img="CAST-lin"),
        "carter": dict(zh="卡特先生", en="Mr. Carter", avatar_img="CAST-carter")}
IMAGES = {"IMG-T-a": "工厂外景", "CAST-lin": "小林定妆", "CAST-carter": "卡特定妆"}

u = U("T-1", 1, "报价入门", "Quoting basics", recap=[["FOB 是装船交货", "FOB: free on board"]])
u.m("m0", "业务场景", "The Case")
u.av(["大家好，今天学报价。"], ["Hi, today we learn quoting."])
u.m("m1", "核心知识", "Key Concepts")
u.vo(["FOB 的意思是装船交货。", "风险在装船时转移。"], ["FOB means free on board.", "Risk passes on loading."],
     L("term", abbr="FOB", zh="装运港船上交货", en="Free On Board"), img=["IMG-T-a"])
u.q("T-1-q1", "choice", {"zh": "FOB 的风险何时转移？", "en": "When does risk pass under FOB?"},
    [("A", "装船时"), ("B", "到港时")], "A", {"zh": "装船时转移。", "en": "On loading."})
u.quiz(["T-1-q1"])
u.m("m3", "实战对话", "Roleplay")
u.dialogue([("carter", "Could you quote FOB Shanghai?", "能报上海 FOB 价吗？"),
            ("lin", "Sure, 680 dollars per ton.", "可以，每吨 680 美元。")],
           img="IMG-T-a", intro_say=["我们来听一段对话。"], intro_en=["Let's listen to a dialogue."])
UNITS = [u]
