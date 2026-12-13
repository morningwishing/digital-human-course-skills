"""渲染测试夹具：两个模块、各一句画外音。"""
from course import U, L

COURSE = dict(title="外贸新人入门", title_en="Foreign Trade Starter", brand="示范品牌")
DIALOGUE_MOD = "m3"
VOICES = {"teacher": dict(voice_type="t", speed=1.0, gap=0.4)}
CAST = {"teacher": dict(zh="讲师", en="Coach", avatar_img=None)}
IMAGES = {}

u = U("R-1", 1, "渲染测试", "Render test", recap=[["要点", "point"]])
u.m("m0", "业务场景", "The Case")
u.vo(["询盘是买家的第一封信。"], ["An inquiry is the buyer's first letter."], L("callout", zh="询盘", en="Inquiry"))
u.m("m1", "核心知识", "Key Concepts")
u.vo(["FOB 是装船交货。"], ["FOB means free on board."], L("term", abbr="FOB", zh="装运港船上交货", en="Free On Board"))
UNITS = [u]
