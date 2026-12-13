"""讲稿构建器。讲稿文件（data/script_src.py 或测试夹具）用 U 按顺序追加 cue。

cue 类型 kind：
  AV  讲师出镜（火山配音 → 蝉镜音频驱动口型），只用于开场和小结
  VO  讲师画外音，讲解主体
  CH  情景对话台词（英文配音，中文作释义）
  QZ  互动点：视频渲染 2 秒定格帧，播放器在此暂停弹题
say / en 是逐句平行列表：讲解时 say 为中文配音原话、en 为英文字幕；对话时 en 为英文原句、zh 为中文释义。
layout 只描述版式和参数，动效由 build_comp 实现。
"""
from __future__ import annotations


def L(type_: str, **kw) -> dict:
    return {"type": type_, **kw}


class U:
    """一个课时。cue 自动编号为 <课时>-NN。"""

    def __init__(self, uid: str, lesson: int, title: str, title_en: str, recap: list):
        self.d = dict(id=uid, lesson=lesson, title=title, title_en=title_en, recap=recap,
                      modules=[], cues=[], questions={}, dialogue=None)
        self.n, self.mod = 0, "m0"

    def _add(self, **c) -> dict:
        self.n += 1
        c = {"id": f"{self.d['id']}-{self.n:02d}", "mod": self.mod, **c}
        self.d["cues"].append(c)
        return c

    def m(self, code: str, title: str, title_en: str) -> "U":
        self.mod = code
        self.d["modules"].append(dict(code=code, title=title, title_en=title_en))
        return self

    def av(self, say: list[str], en: list[str]) -> dict:
        return self._add(kind="AV", say=list(say), en=list(en), layout=L("avatar", mode="full"))

    def vo(self, say: list[str], en: list[str], layout: dict, img=(), hold: float = 0.0) -> dict:
        return self._add(kind="VO", say=list(say), en=list(en), layout=layout, img=list(img), hold=hold)

    def dialogue(self, lines: list[tuple[str, str, str]], img: str, intro_say: list[str], intro_en: list[str]) -> None:
        """lines: [(说话人, 英文原句, 中文释义)]。第一遍只听，不显示文字。"""
        self.d["dialogue"] = dict(lines=[dict(who=w, en=e, zh=z) for w, e, z in lines], img=img)
        self.vo(intro_say, intro_en, L("title", kicker="情景对话 · Dialogue"), img=[img])
        for k, (w, e, z) in enumerate(lines, 1):
            self._add(kind="CH", who=w, line=e, zh=[z], stem=f"CH-{self.d['id']}-D{k}", phase="listen",
                      layout=L("listen", speaker=w), img=[img])

    def review(self, say=("我们再看一遍对话。",), en=("Let's go through the dialogue again.",)) -> None:
        self.vo(list(say), list(en), L("title", kicker="对话回顾 · Review"))
        for k, ln in enumerate(self.d["dialogue"]["lines"], 1):
            self._add(kind="CH", who=ln["who"], line=ln["en"], zh=[ln["zh"]], stem=f"CH-{self.d['id']}-D{k}",
                      phase="review", layout=L("chat", speaker=ln["who"]), img=[self.d["dialogue"]["img"]])

    def quiz(self, qids: list[str], say=("请回答问题。",), en=("Please answer the questions.",), replay=False) -> dict:
        self.vo(list(say), list(en), L("quiz_intro"))
        return self._add(kind="QZ", questions=list(qids), replay=replay, layout=L("quiz_hold"), est=2.0)

    def q(self, qid: str, kind: str, stem: dict, options, answer, explain: dict) -> None:
        """kind=choice：options 为 [(key, 文本)]，answer 为 key；kind=match：options 为 [(左, 右)]，answer 为 {左: 右}。"""
        q = dict(id=qid, kind=kind, stem=stem, answer=answer, explain=explain)
        if kind == "match":
            q["pairs"] = [dict(left=a, right=b) for a, b in options]
        else:
            q["options"] = [dict(key=k, text=t) for k, t in options]
        self.d["questions"][qid] = q
