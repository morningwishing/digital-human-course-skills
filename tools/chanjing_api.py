"""蝉镜开放平台：讲师配音 → 上传 → 公共形象对口型 → 等待 → 下载到 shared/clips/raw/，取代网页手动操作。

用法：
  python tools/chanjing_api.py verify --go                     接入验收：独立 TTS → 数字人视频（会扣约 5 蝉豆；不加 --go 不发请求）
  python tools/chanjing_api.py balance                         查蝉豆余额
  python tools/chanjing_api.py persons [--name 金晶-教师]        查公共形象和可用姿态（含能否换背景）
  python tools/chanjing_api.py run [--unit U] [--only STEM] [--go] [--green] [--jobs avatar|pip]
      不加 --go 只列出待生成段数、时长和预计蝉豆，不发请求（防止误花钱）；已下载的段跳过。
      --green：去背景 + 绿幕底（形象支持 bg_replace 时），导入时用 chanjing.py ingest --key。
  下载完成后运行：python tools/chanjing.py ingest --unit U

密钥：服务端配置 .env.local（已被 .gitignore 忽略）里的 CHANJING_APP_ID、CHANJING_SECRET_KEY（在 https://www.chanjing.cc/platform/api_keys 获取）。
接口文档：https://doc.chanjing.cc/api/video-synthesis/synthesize-digital-person-video.html
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

BASE = "https://open-api.chanjing.cc"
PERSON = "思妍-教育"                 # 2026-10-18 用户最终确定（试过听荷-休闲、徐妍-专业后选回思妍；第 5、7 课旧素材仍是乐欣）
PERSON_VOICE = "C-CASE-c4248aeba101414c82e40a1909318559"   # 思妍在蝉镜的原配声音“温柔爽朗女声”，用户看小样后确定
PERSON_GENDER = "female"            # 必须与讲师配音（小何 2.0 zh_female_xiaohe_uranus_bigtts）性别一致
FIGURE = "whole_body"               # 网页版“站姿”
W, H = 1920, 1080
GREEN = "#00B140"                   # 与 chanjing.GREEN 同色，--key 抠像用
BEANS_PER_SEC = 2                   # 高质版实测：10.36 秒扣 22 蝉豆（按整秒向上取整 × 2）
POLL_FILE = 2.0
DOWNLOAD_TRIES = 4                  # 下载断线重试次数（含第一次）
FILE_STATUS = {98: "内容安全检测未通过", 99: "文件已被标记删除", 100: "文件已被清除"}


TOKEN_EARLY = 300                   # 令牌提前 5 分钟刷新
AUDIO_POLL = (3, 10, 5 * 60)        # 独立 TTS 轮询：首次 3 秒、上限 10 秒、总超时 5 分钟
VIDEO_POLL = (5, 15, 20 * 60)       # 视频轮询：首次 5 秒、上限 15 秒、总超时 20 分钟


def backoff(first: float, cap: float, total: float) -> list[float]:
    """固定下限 + 指数退避的等待序列，累计不超过总超时。"""
    out, d = [], first
    while sum(out) + d <= total:
        out.append(d)
        d = min(d * 2, cap)
    return out


def expiry(expire_in: int, now: float) -> float:
    """expire_in 规范只写“过期时间”：大于 10^9 视为绝对时间戳（文档示例 1721289220），否则视为剩余秒数。"""
    return float(expire_in) if expire_in > 1_000_000_000 else now + expire_in


class Client:
    """服务端客户端：密钥只从服务端配置读取；令牌只在内存里，不落盘、不打印；所有报错和日志都去掉密钥与令牌。"""

    def __init__(self, app_id: str, secret_key: str, http=requests, sleep=time.sleep, clock=time.time):
        self.app_id, self.secret, self.http, self.sleep, self.clock = app_id, secret_key, http, sleep, clock
        self._token, self._exp = None, 0.0
        self.log: list[dict] = []          # 脱敏调用记录：接口路径、code、trace_id、耗时
        self.last: dict = {}

    @classmethod
    def from_env(cls) -> "Client":
        return cls(lib.env("CHANJING_APP_ID"), lib.env("CHANJING_SECRET_KEY"))

    def _clean(self, s) -> str:
        s = str(s)
        for k in (self.secret, self._token):
            if k:
                s = s.replace(k, "***")
        return s

    def _check(self, r, method: str, path: str, what: str, t0: float):
        short = path.replace("/open/v1", "") if path.startswith("/open/v1") else "（对象存储）"
        if r.status_code != 200:
            self.last = {"path": short, "http": r.status_code}
            raise RuntimeError(f"蝉镜{what}失败：{method} {short} HTTP {r.status_code}：{self._clean(r.text[:300])}")
        j = r.json()
        self.last = {"path": short, "code": j.get("code"), "trace_id": j.get("trace_id"),
                     "ms": round((time.monotonic() - t0) * 1000)}
        self.log.append(dict(self.last, method=method))
        if j.get("code") != 0:
            raise RuntimeError(f"蝉镜{what}失败：{method} {short} code={j.get('code')} msg={self._clean(j.get('msg', ''))} "
                               f"trace_id={j.get('trace_id')}")
        return j.get("data")

    def token(self) -> str:
        if not self._token or self.clock() >= self._exp - TOKEN_EARLY:
            self._token = None
            t0 = time.monotonic()
            r = self.http.request("POST", BASE + "/open/v1/access_token", timeout=30,
                                  headers={"Content-Type": "application/json; charset=utf-8"},
                                  json={"app_id": self.app_id, "secret_key": self.secret})
            d = self._check(r, "POST", "/open/v1/access_token", "获取令牌", t0)
            self._token, self._exp = d["access_token"], expiry(int(d.get("expire_in") or 0), self.clock())
        return self._token

    def call(self, method: str, path: str, what: str, params=None, json=None):
        tok = self.token()
        t0 = time.monotonic()
        r = self.http.request(method, BASE + path, timeout=60, params=params, json=json,
                              headers={"access_token": tok, "Content-Type": "application/json; charset=utf-8"})
        return self._check(r, method, path, what, t0)

    def balance(self) -> int:
        return int(self.call("GET", "/open/v1/user_duration", "查余额")["resi_total_bean"])

    # ---------- 独立 TTS ----------
    def list_audio(self, page: int = 1, size: int = 20) -> list[dict]:
        return self.call("GET", "/open/v1/list_common_audio", "查公共音色", params={"page": page, "size": size}).get("list") or []

    def create_audio_task(self, audio_man: str, text: str, speed: float = 1) -> str:
        body = {"audio_man": audio_man, "speed": speed, "text": {"text": text, "plain_text": text}}
        return self.call("POST", "/open/v1/create_audio_task", "提交语音合成", json=body)["task_id"]

    def wait_audio(self, task_id: str, timeout: float = AUDIO_POLL[2]) -> dict:
        """成功：status==9 且 full.url 非空；errMsg / errReason 非空立即停；其他一律继续轮询直到超时。"""
        waits, d = backoff(AUDIO_POLL[0], AUDIO_POLL[1], timeout), {}
        for k in range(len(waits) + 1):
            d = self.call("POST", "/open/v1/audio_task_state", "查语音合成状态", json={"task_id": task_id}) or {}
            if d.get("errMsg") or d.get("errReason"):
                raise RuntimeError(f"语音合成任务 {task_id} 失败：errMsg={d.get('errMsg')!r} errReason={d.get('errReason')!r} "
                                   f"trace_id={self.last.get('trace_id')}")
            if d.get("status") == 9 and (d.get("full") or {}).get("url"):
                return d
            if k < len(waits):
                self.sleep(waits[k])
        raise TimeoutError(f"语音合成任务 {task_id} 超时：status={d.get('status')} errMsg={d.get('errMsg')!r} "
                           f"errReason={d.get('errReason')!r} trace_id={self.last.get('trace_id')}")

    # ---------- 文件、形象、视频 ----------
    def upload(self, path: Path, service: str = "make_video_audio") -> str:
        path = Path(path)
        d = self.call("GET", "/open/v1/common/create_upload_url", "申请上传地址", params={"service": service, "name": path.name})
        r = self.http.request("PUT", d["sign_url"], data=path.read_bytes(), timeout=300,
                              headers={"Content-Type": d["mime_type"]})      # 对象存储签名地址：不带令牌
        if r.status_code >= 300:
            raise RuntimeError(f"上传 {path.name} 失败 HTTP {r.status_code}")
        for _ in range(60):
            st = self.call("GET", "/open/v1/common/file_detail", "查文件状态", params={"id": d["file_id"]})["status"]
            if st == 1:
                return d["file_id"]
            if st in FILE_STATUS:
                raise RuntimeError(f"{path.name} 上传后不可用：{FILE_STATUS[st]}（status={st}）")
            self.sleep(POLL_FILE)
        raise TimeoutError(f"{path.name} 上传后 2 分钟仍未同步")

    def persons(self):
        page = 1
        while True:
            d = self.call("GET", "/open/v1/list_common_dp", "查公共形象", params={"page": page, "size": 50})
            yield from d.get("list") or []
            info = d.get("page_info") or {}
            if not d.get("list") or page >= info.get("total_page", page):
                return
            page += 1

    def find_person(self, name: str = PERSON, figure: str = FIGURE) -> tuple[dict, dict]:
        for p in self.persons():
            if p.get("name") == name:
                figs = p.get("figures") or []
                fig = next((f for f in figs if f.get("type") == figure), figs[0] if figs else None)
                if fig:
                    return p, fig
        raise LookupError(f"公共形象里没有找到“{name}”")

    def create_video(self, payload: dict) -> str:
        return self.call("POST", "/open/v1/create_video", "提交生成", json=payload)

    def wait_video(self, vid: str, timeout: float = VIDEO_POLL[2]) -> dict:
        """completed 且 video_url 非空即成功；failed 报 msg；other 立即停；其余继续轮询。进度读 queue_desc，错误读 msg。"""
        waits, d = backoff(VIDEO_POLL[0], VIDEO_POLL[1], timeout), {}
        for k in range(len(waits) + 1):
            d = self.call("GET", "/open/v1/video", "查视频进度", params={"id": vid}) or {}
            q = d.get("queue_status")
            if q == "completed" and d.get("video_url"):
                return d
            if q == "failed":
                raise RuntimeError(f"视频 {vid} 生成失败：msg={d.get('msg')!r} trace_id={self.last.get('trace_id')}")
            if q == "other":
                raise RuntimeError(f"视频 {vid} 状态异常：queue_status=other msg={d.get('msg')!r} "
                                   f"queue_desc={d.get('queue_desc')!r} trace_id={self.last.get('trace_id')}")
            print(f"  … 视频 {vid}：{q} {d.get('progress', '')}% {d.get('queue_desc') or ''}".rstrip(), flush=True)
            if k < len(waits):
                self.sleep(waits[k])
        raise TimeoutError(f"视频 {vid} 超时：queue_status={d.get('queue_status')} msg={d.get('msg')!r} "
                           f"queue_desc={d.get('queue_desc')!r} trace_id={self.last.get('trace_id')}")

    def download(self, url: str, dst: Path, tries: int = DOWNLOAD_TRIES) -> Path:
        """下载中途断线（大文件常见）自动从头重下，最多 tries 次；全部失败才报错，不留半截文件。"""
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + ".part")
        for k in range(tries):
            try:
                r = self.http.request("GET", url, stream=True, timeout=300)
                r.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
                tmp.replace(dst)
                return dst
            except (requests.RequestException, ConnectionError) as e:
                tmp.unlink(missing_ok=True)
                if k == tries - 1:
                    raise
                print(f"  … 下载中断（{type(e).__name__}），{5 * (k + 1)} 秒后第 {k + 2} 次重下", flush=True)
                self.sleep(5 * (k + 1))
        return dst


def video_payload(person_id: str, fig: dict, file_id: str, green: bool = False, bg_color: str | None = None) -> dict:
    """横版 1920×1080，形象按画面高度缩放并水平居中（与网页版默认位置一致，导入时按 chanjing.CROP 裁切）。"""
    h = H
    w = round(fig["width"] * H / fig["height"] / 2) * 2
    person = {"id": person_id, "figure_type": fig["type"], "x": (W - w) // 2, "y": 0, "width": w, "height": h}
    p = {"person": person, "audio": {"type": "audio", "file_id": file_id, "volume": 100, "language": "cn"},
         "screen_width": W, "screen_height": H, "model": 1, "resolution_rate": 0, "hide_subtitle": True}
    if green or bg_color:              # 去背景，换成纯色：绿幕（抠像用）或课程讲师窗口底色（直接裁切用）
        person["is_remove_bg"] = True
        p["bg_color"] = GREEN if green else bg_color
    return p


def _duration(root: Path, j: dict) -> float:
    meta = root / "shared" / "audio" / f"{j['stem']}.json"
    return lib.read_json(meta)["duration"] if meta.exists() else lib.ffprobe_duration(root / j["audio"])


def plan(root: Path = lib.ROOT, unit: str | None = None, only: str | None = None, jobs: str = "avatar") -> list[dict]:
    """jobs：avatar（开场/小结讲师窗口）或 pip（全程讲师小窗，见 teacher_pip.py）。"""
    jobs = lib.read_json(root / "shared" / "clips" / f"{jobs}_jobs.json")["jobs"]
    raw = root / "shared" / "clips" / "raw"
    out = []
    for j in jobs:
        if (unit and j["unit"] != unit) or (only and j["stem"] != only) or (raw / f"{j['stem']}.mp4").exists():
            continue
        if not (root / j["audio"]).exists():
            raise FileNotFoundError(f"{j['stem']} 还没有配音：{j['audio']}（先运行 volc_tts.py run）")
        out.append({**j, "duration": _duration(root, j)})
    return out


def estimate_beans(todo: list[dict]) -> int:
    return sum(math.ceil(j["duration"]) * BEANS_PER_SEC for j in todo)


def run(root: Path = lib.ROOT, unit: str | None = None, only: str | None = None, go: bool = False,
        green: bool = False, client: Client | None = None, jobs: str = "avatar") -> list[Path]:
    todo = plan(root, unit, only, jobs)
    secs, beans = sum(j["duration"] for j in todo), estimate_beans(todo)
    names = "、".join(j["stem"] for j in todo) or "无"
    if not go:
        print(f"待生成 {len(todo)} 段（{names}），共 {secs:.1f} 秒，预计约 {beans} 蝉豆（高质版）；未加 --go，未发请求")
        return []
    if not todo:
        print("没有待生成的段")
        return []
    c = client or Client.from_env()
    raw = root / "shared" / "clips" / "raw"
    beans = estimate_beans([j for j in todo if not (raw / f"{j['stem']}.pending.json").exists()])
    have = c.balance()
    if have < beans:
        raise RuntimeError(f"蝉豆余额不足：需要约 {beans}，账户剩 {have}；未上传、未提交任何任务")
    person, fig = c.find_person()
    if _gender(person.get("gender")) != PERSON_GENDER:
        raise RuntimeError(f"形象“{person.get('name')}”性别为 {person.get('gender')}，与讲师配音（{PERSON_GENDER}）不一致，已停止")
    if green and not fig.get("bg_replace", False):
        raise RuntimeError(f"“{PERSON}”的 {fig['type']} 姿态不支持换背景，不能用 --green")
    brand = root / "data" / "brand.json"
    bd = lib.read_json(brand) if brand.exists() else {}
    bg = (bd.get("teacher_bg") or bd.get("panel")) if (not green and fig.get("bg_replace") and bd) else None
    print(f"余额 {have} 蝉豆，本次约 {beans}；形象 {person['name']}（{person.get('gender')}，{fig['type']} {fig['width']}×{fig['height']}）"
          + (f"；去背景，底色 {GREEN if green else bg}" if (green or bg) else "；保留原背景"))
    done = []
    raw.mkdir(parents=True, exist_ok=True)
    for j in todo:                      # 基础版账号并发 1：逐段提交、等完成再下一段
        pend = raw / f"{j['stem']}.pending.json"
        if pend.exists():               # 上次已提交（已扣费）但没下载完：接着等原任务，绝不重复提交
            info = lib.read_json(pend)
            vid, fid, payload = info["video_id"], info.get("file_id"), info.get("payload")
            print(f"↻ {j['stem']} 接着等上次提交的任务 {vid}（不重复扣费）", flush=True)
        else:
            fid = c.upload(root / j["audio"])
            payload = video_payload(person["id"], fig, fid, green, bg)
            vid = c.create_video(payload)
            lib.write_json(pend, {"stem": j["stem"], "video_id": vid, "file_id": fid, "payload": payload})
            print(f"↑ {j['stem']} 已提交（{j['duration']:.1f} 秒），任务 {vid}", flush=True)
        d = c.wait_video(vid)
        dst = c.download(d["video_url"], raw / f"{j['stem']}.mp4")
        lib.write_json(raw / f"{j['stem']}.api.json", {"stem": j["stem"], "video_id": vid, "file_id": fid,
                                                         "duration": d.get("duration"), "payload": payload})
        pend.unlink(missing_ok=True)
        print(f"✓ {j['stem']} → {dst}")
        done.append(dst)
    print(f"完成 {len(done)} 段，余额剩 {c.balance()} 蝉豆。下一步：python tools/chanjing.py ingest --unit {unit or '<课时>'}"
          + (" --jobs pip --pip" if jobs == "pip" else " --key" if green else ""))
    return done


# ---------------- 接入验收：独立 TTS → 数字人视频 ----------------
VERIFY_TEXT = "这是一条蝉镜开放平台接入验收语音。"
_CJK = re.compile(r"[一-鿿]")


def _meaningful(name: str) -> bool:
    name = re.sub(r"[​-‏﻿]", "", name or "").strip()
    if len(_CJK.findall(name)) >= 2:
        return True
    return bool(re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,30}", name))     # 纯字母人名，如 Emma；排除 voice_0032 这类编号


def pick_voice(voices: list[dict]) -> dict:
    """不盲取第一个：名称有含义；优先中文名的中文音色，再优先女声（与课程讲师一致）。"""
    good = [v for v in voices if v.get("id") and _meaningful(v.get("name", ""))]
    if not good:
        raise LookupError("公共音色第 1 页里没有名称有含义的音色")
    zh = lambda v: bool(_CJK.search(v.get("name", ""))) or str(v.get("lang", "")).lower().startswith(("zh", "cn"))
    return sorted(good, key=lambda v: (not zh(v), str(v.get("gender", "")).lower() not in ("female", "女")))[0]


def _gender(g) -> str:
    g = str(g or "").strip().lower()
    return {"女": "female", "f": "female", "男": "male", "m": "male"}.get(g, g)


def pick_person(people: list[dict], figure: str = FIGURE, gender: str | None = None) -> tuple[dict, dict]:
    """从列表里挑名称有含义、有形态、且性别与音色一致的数字人（按列表顺序取第一个合格的）；形态优先站姿 whole_body。"""
    for p in people:
        figs = p.get("figures") or []
        if gender and _gender(p.get("gender")) != _gender(gender):
            continue
        if p.get("id") and figs and _meaningful(p.get("name", "")):
            return p, next((f for f in figs if f.get("type") == figure), figs[0])
    raise LookupError("公共数字人第 1 页里没有名称有含义、带形态" + (f"且性别为 {gender} " if gender else "") + "的数字人")


def check_url(url: str, http=requests) -> dict:
    """实际下载一遍：HTTP 200 且字节数 > 0 才算可访问（TLS 校验保持默认开启）。"""
    r = http.request("GET", url, stream=True, timeout=120)
    n = 0
    if r.status_code == 200:
        for chunk in r.iter_content(chunk_size=1 << 16):
            n += len(chunk or b"")
    head = (getattr(r, "headers", None) or {}).get("Content-Length")
    out = {"http": r.status_code, "bytes": n, "ok": r.status_code == 200 and n > 0}
    if head is not None:
        out["content_length"] = int(head)
        out["ok"] = out["ok"] and int(head) > 0
    return out


def verify(c: Client, out_dir: Path | None = None, text: str = VERIFY_TEXT, resume_task: str | None = None,
           voice: dict | None = None) -> dict:
    """resume_task：上一次已提交且成功的 TTS 任务号——续跑时不重复提交 TTS（voice 传当时选定的音色，仅用于记录）。"""
    out_dir = Path(out_dir or lib.ROOT / "work" / "chanjing")
    t0, steps = time.monotonic(), []

    def step(name, **kw):
        steps.append({"step": name, **{k: v for k, v in c.last.items() if k in ("path", "code", "trace_id")}, **kw,
                      "t": round(time.monotonic() - t0, 1)})
        print(f"[{steps[-1]['t']:>6.1f}s] {name}：" + "，".join(f"{k}={v}" for k, v in steps[-1].items() if k not in ("step", "t")),
              flush=True)

    if resume_task:
        task, voice = resume_task, voice or {}
        step("2–3 续跑：沿用已提交的 TTS 任务", task_id=task, voice_id=voice.get("id"), voice_name=voice.get("name"))
    else:
        voices = c.list_audio(1, 20)
        step("1 令牌 + 2 公共音色列表", count=len(voices))
        voice = pick_voice(voices)
        step("2 选定音色", voice_id=voice["id"], voice_name=voice.get("name"), lang=voice.get("lang"), gender=voice.get("gender"))
        task = c.create_audio_task(voice["id"], text, 1)
        step("3 提交独立 TTS", task_id=task)
    a = c.wait_audio(task)
    audio_url, audio_dur = a["full"]["url"], float(a["full"].get("duration") or 0)
    step("4 TTS 完成", task_id=task, status=a.get("status"), audio_duration=audio_dur)
    people = c.call("GET", "/open/v1/list_common_dp", "查公共形象", params={"page": 1, "size": 20}).get("list") or []
    step("5 公共数字人列表", count=len(people))
    vg = _gender(voice.get("gender"))
    if vg not in ("female", "male"):
        raise LookupError(f"音色“{voice.get('name')}”性别未知，无法保证数字人与声音性别一致，已停止")
    person, fig = pick_person(people, gender=vg)
    step("5 选定数字人", person_id=person["id"], person_name=person.get("name"), gender=person.get("gender"), figure=fig["type"],
         width=fig["width"], height=fig["height"], bg_replace=fig.get("bg_replace"))
    body = {"person": {"id": person["id"], "figure_type": fig["type"], "width": fig["width"], "height": fig["height"]},
            "audio": {"type": "audio", "wav_url": audio_url, "volume": 100},
            "screen_width": fig["width"], "screen_height": fig["height"]}
    vid = c.create_video(body)
    step("6 提交数字人视频", video_id=vid)
    v = c.wait_video(vid)
    step("7 视频完成", video_id=vid, queue_status=v.get("queue_status"), video_duration=v.get("duration"))
    ca, cv = check_url(audio_url, c.http), check_url(v["video_url"], c.http)
    diff = abs(float(v.get("duration") or 0) - audio_dur)
    checks = {"audio_url": ca, "video_url": cv, "audio_duration": audio_dur, "video_duration": v.get("duration"),
              "duration_diff": round(diff, 3), "duration_ok": diff <= 2.0}
    passed = ca["ok"] and cv["ok"] and checks["duration_ok"]
    step("8 验收", passed=passed, audio_http=ca["http"], audio_bytes=ca["bytes"], video_http=cv["http"],
         video_bytes=cv["bytes"], duration_diff=checks["duration_diff"])
    rep = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "app_id": c.app_id, "passed": passed, "voice": voice,
           "person": {"id": person["id"], "name": person.get("name"), "gender": person.get("gender"), "figure": fig}, "audio_task_id": task,
           "video_id": vid, "audio_url": audio_url, "video_url": v["video_url"], "checks": checks, "steps": steps,
           "calls": c.log, "request_body": body,
           "note": "音频 URL 与视频 URL 由蝉镜临时托管，不是永久存储，需尽快转存。"}
    name = f"验收_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / name).write_text(c._clean(json.dumps(rep, ensure_ascii=False, indent=1)), encoding="utf-8")
    rep["file"] = name
    return rep


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("balance")
    v = sub.add_parser("verify")
    v.add_argument("--resume-task", help="沿用已成功的 TTS 任务号，不重复提交")
    v.add_argument("--voice-id")
    v.add_argument("--voice-name")
    v.add_argument("--voice-gender", help="female / male，续跑时必填，用于匹配同性别数字人")
    v.add_argument("--go", action="store_true", help="真正发请求（会扣蝉豆）；不加只说明")
    p = sub.add_parser("persons")
    p.add_argument("--name")
    r = sub.add_parser("run")
    r.add_argument("--unit")
    r.add_argument("--only")
    r.add_argument("--go", action="store_true")
    r.add_argument("--green", action="store_true")
    r.add_argument("--jobs", default="avatar", choices=["avatar", "pip"])
    a = ap.parse_args(argv)
    if a.cmd == "verify" and not a.go:
        print("接入验收会真实调用独立 TTS 和数字人视频（约扣 5 蝉豆）；未加 --go，未发请求")
    elif a.cmd == "verify":
        rep = verify(Client.from_env(), resume_task=a.resume_task,
                     voice={"id": a.voice_id, "name": a.voice_name, "gender": a.voice_gender} if a.resume_task else None)
        print(("验收通过" if rep["passed"] else "验收未通过") + f"；记录：work/chanjing/{rep['file']}")
        print(f"音频 URL：{rep['audio_url']}")
        print(f"视频 URL：{rep['video_url']}")
        print(f"注意：{rep['note']}")
    elif a.cmd == "balance":
        print(f"蝉豆余额：{Client.from_env().balance()}")
    elif a.cmd == "persons":
        for p in Client.from_env().persons():
            if a.name and a.name not in p.get("name", ""):
                continue
            figs = "；".join(f"{f.get('type')} {f.get('width')}×{f.get('height')}" + (" 可换背景" if f.get("bg_replace") else "")
                            for f in p.get("figures") or [])
            print(f"{p.get('name')}  id={p.get('id')}  {figs}")
    else:
        run(unit=a.unit, only=a.only, go=a.go, green=a.green, jobs=a.jobs)


if __name__ == "__main__":
    main()
