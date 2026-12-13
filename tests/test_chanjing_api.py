"""蝉镜开放平台接入：用假的接口服务器测试，不联网、不花蝉豆、不需要真实密钥。"""
import json

import pytest

import chanjing_api
import lib

SECRET = "sk-test-secret-9999"


class FakeResp:
    def __init__(self, body=None, status=200, content=b""):
        self.body, self.status_code, self.content = body, status, content
        self.text = json.dumps(body, ensure_ascii=False) if body is not None else ""

    def json(self):
        return self.body

    def iter_content(self, chunk_size=1):
        yield self.content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeHTTP:
    """按 (方法, 路径) 路由；handler 返回 data（自动包成 code=0），或返回 FakeResp。"""

    def __init__(self):
        self.calls, self.routes = [], {}

    def on(self, method, path, handler):
        self.routes[(method, path)] = handler

    def request(self, method, url, headers=None, params=None, json=None, data=None, timeout=None, stream=False):
        path = url.replace(chanjing_api.BASE, "")
        self.calls.append(dict(method=method, path=path, headers=headers or {}, params=params, json=json, data=data))
        h = self.routes[(method, path)]
        r = h(params=params, json=json, data=data, headers=headers or {})
        return r if isinstance(r, FakeResp) else FakeResp({"code": 0, "msg": "success", "trace_id": "t", "data": r})

    def paths(self):
        return [c["path"] for c in self.calls]


@pytest.fixture
def http():
    f = FakeHTTP()
    f.on("POST", "/open/v1/access_token", lambda json, **k: {"access_token": "tok-1", "expire_in": 9999999999})
    return f


def client(http):
    return chanjing_api.Client("app-1", SECRET, http=http, sleep=lambda s: None)


def test_token_fetched_once_and_sent_as_header(http):
    http.on("GET", "/open/v1/user_duration", lambda **k: {"resi_total_bean": 2020, "bean_day30": 0})
    c = client(http)
    assert c.balance() == 2020
    assert c.balance() == 2020
    assert http.paths().count("/open/v1/access_token") == 1
    assert http.calls[0]["json"] == {"app_id": "app-1", "secret_key": SECRET}
    assert http.calls[1]["headers"]["access_token"] == "tok-1"


def test_api_error_raises_without_secret(http):
    http.on("GET", "/open/v1/user_duration",
            lambda **k: FakeResp({"code": 50000, "msg": f"bad key {SECRET}", "trace_id": "x", "data": None}))
    with pytest.raises(RuntimeError) as e:
        client(http).balance()
    m = str(e.value)
    assert "bad key" in m and SECRET not in m and SECRET[-4:] not in m and SECRET[:8] not in m
    assert "/user_duration" in m and "50000" in m and "trace_id=x" in m


def test_upload_audio_flow(http, tmp_path):
    mp3 = tmp_path / "AV-1-01.mp3"
    mp3.write_bytes(b"ID3fake")
    http.on("GET", "/open/v1/common/create_upload_url",
            lambda params, **k: {"sign_url": "https://oss.example/put?sig", "file_id": "f-1", "mime_type": "audio/mpeg"})
    http.on("PUT", "https://oss.example/put?sig", lambda **k: FakeResp(None))
    states = iter([0, 0, 1])
    http.on("GET", "/open/v1/common/file_detail", lambda params, **k: {"id": params["id"], "status": next(states)})
    assert client(http).upload(mp3) == "f-1"
    up = [c for c in http.calls if c["path"] == "/open/v1/common/create_upload_url"][0]
    assert up["params"] == {"service": "make_video_audio", "name": "AV-1-01.mp3"}
    put = [c for c in http.calls if c["method"] == "PUT"][0]
    assert put["headers"]["Content-Type"] == "audio/mpeg" and put["data"] == b"ID3fake"
    assert "access_token" not in put["headers"]          # 签名地址是对象存储，不能带令牌


def test_upload_rejected_by_safety_check(http, tmp_path):
    mp3 = tmp_path / "a.mp3"
    mp3.write_bytes(b"x")
    http.on("GET", "/open/v1/common/create_upload_url",
            lambda **k: {"sign_url": "https://oss.example/p", "file_id": "f-2", "mime_type": "audio/mpeg"})
    http.on("PUT", "https://oss.example/p", lambda **k: FakeResp(None))
    http.on("GET", "/open/v1/common/file_detail", lambda **k: {"id": "f-2", "status": 98})
    with pytest.raises(RuntimeError, match="安全"):
        client(http).upload(mp3)


def persons_page(params, **k):
    pages = {1: [{"id": "p-a", "name": "柳健-专业", "figures": []}],
             2: [{"id": "p-jj", "name": chanjing_api.PERSON, "gender": "female", "figures": [
                 {"type": "sit_body", "width": 1080, "height": 1080, "bg_replace": False},
                 {"type": "whole_body", "width": 1080, "height": 1920, "bg_replace": True}]}]}
    return {"list": pages.get(params["page"], []), "page_info": {"page": params["page"], "total_page": 2}}


def test_find_person_pages_and_picks_figure(http):
    http.on("GET", "/open/v1/list_common_dp", persons_page)
    p, fig = client(http).find_person(chanjing_api.PERSON)
    assert p["id"] == "p-jj" and fig["type"] == "whole_body"
    with pytest.raises(LookupError):
        client(http).find_person("不存在的人")


def test_video_payload_centered_landscape_hq_no_subtitle():
    fig = {"type": "whole_body", "width": 1080, "height": 1920}
    p = chanjing_api.video_payload("p-jj", fig, "f-1")
    assert p["screen_width"] == 1920 and p["screen_height"] == 1080
    assert p["model"] == 1 and p["hide_subtitle"] is True and p["resolution_rate"] == 0
    assert p["audio"] == {"type": "audio", "file_id": "f-1", "volume": 100, "language": "cn"}
    per = p["person"]
    assert per["id"] == "p-jj" and per["figure_type"] == "whole_body"
    assert per["height"] == 1080 and per["width"] == 608 and per["x"] == 656 and per["y"] == 0
    g = chanjing_api.video_payload("p-jj", fig, "f-1", green=True)
    assert g["bg_color"] == "#00B140" and g["person"]["is_remove_bg"] is True


def test_wait_video_by_queue_status(http):
    seq = iter([{"queue_status": "queued", "queue_desc": "排队第 2 位"}, {"queue_status": "processing", "progress": 50},
                {"queue_status": "completed", "video_url": "https://cdn/v.mp4", "duration": 10}])
    http.on("GET", "/open/v1/video", lambda params, **k: {"id": params["id"], **next(seq)})
    sleeps = []
    c = chanjing_api.Client("app-1", SECRET, http=http, sleep=sleeps.append)
    assert c.wait_video("v-1")["video_url"] == "https://cdn/v.mp4"
    assert sleeps == [5, 10]                                   # 首次 5 秒，指数退避


def test_wait_video_failed_reports_msg(http):
    http.on("GET", "/open/v1/video", lambda params, **k: {"id": params["id"], "queue_status": "failed", "msg": "音频格式不支持",
                                                          "queue_desc": "x"})
    with pytest.raises(RuntimeError, match="音频格式不支持"):
        client(http).wait_video("v-2")


def test_wait_video_other_stops_immediately(http):
    n = []
    http.on("GET", "/open/v1/video", lambda params, **k: n.append(1) or {"id": params["id"], "queue_status": "other",
                                                                         "msg": "m1", "queue_desc": "d1"})
    with pytest.raises(RuntimeError) as e:
        client(http).wait_video("v-3")
    assert len(n) == 1 and "other" in str(e.value) and "m1" in str(e.value) and "d1" in str(e.value)


def test_wait_video_completed_without_url_keeps_polling_then_times_out(http):
    http.on("GET", "/open/v1/video", lambda params, **k: {"id": params["id"], "queue_status": "completed", "video_url": ""})
    sleeps = []
    c = chanjing_api.Client("app-1", SECRET, http=http, sleep=sleeps.append)
    with pytest.raises(TimeoutError, match="trace"):
        c.wait_video("v-4", timeout=40)
    assert sleeps == [5, 10, 15]                               # 累计等待不超过总超时


def test_backoff_sequences():
    assert chanjing_api.backoff(3, 10, 40) == [3, 6, 10, 10, 10]
    assert chanjing_api.backoff(5, 15, 50) == [5, 10, 15, 15]


def test_wait_audio_success(http):
    seq = iter([{"status": 1}, {"status": 9, "full": {"url": "", "duration": 0}},
                {"status": 9, "full": {"url": "https://cdn/a.mp3", "duration": 3.2}}])
    http.on("POST", "/open/v1/audio_task_state", lambda json, **k: {"id": json["task_id"], **next(seq)})
    sleeps = []
    c = chanjing_api.Client("app-1", SECRET, http=http, sleep=sleeps.append)
    d = c.wait_audio("t-1")
    assert d["full"]["url"] == "https://cdn/a.mp3" and d["full"]["duration"] == 3.2
    assert sleeps == [3, 6]


def test_wait_audio_error_fields_stop(http):
    http.on("POST", "/open/v1/audio_task_state", lambda json, **k: {"status": 2, "errMsg": "文本为空", "errReason": "empty"})
    with pytest.raises(RuntimeError) as e:
        client(http).wait_audio("t-2")
    assert "文本为空" in str(e.value) and "empty" in str(e.value)


def test_wait_audio_timeout_reports_last_state(http):
    http.on("POST", "/open/v1/audio_task_state", lambda json, **k: {"status": -1, "errMsg": "", "errReason": ""})
    with pytest.raises(TimeoutError) as e:
        chanjing_api.Client("app-1", SECRET, http=http, sleep=lambda s: None).wait_audio("t-3", timeout=20)
    assert "status=-1" in str(e.value) and "trace" in str(e.value)


def test_create_audio_task_body(http):
    http.on("POST", "/open/v1/create_audio_task", lambda json, **k: {"task_id": "t-9"})
    assert client(http).create_audio_task("man-1", "你好。") == "t-9"
    body = [c for c in http.calls if c["path"] == "/open/v1/create_audio_task"][0]["json"]
    assert body == {"audio_man": "man-1", "speed": 1, "text": {"text": "你好。", "plain_text": "你好。"}}


def test_token_refresh_before_expiry(http):
    now = [1000.0]
    http.on("POST", "/open/v1/access_token", lambda json, **k: {"access_token": "tok-x", "expire_in": 3600})
    http.on("GET", "/open/v1/user_duration", lambda **k: {"resi_total_bean": 1})
    c = chanjing_api.Client("app-1", SECRET, http=http, sleep=lambda s: None, clock=lambda: now[0])
    c.balance()
    now[0] += 3600 - 200                                       # 离过期不到 5 分钟：提前刷新
    c.balance()
    assert http.paths().count("/open/v1/access_token") == 2
    assert chanjing_api.expiry(1721289220, 1000.0) == 1721289220          # 绝对时间戳
    assert chanjing_api.expiry(3600, 1000.0) == 4600                       # 相对秒数


def test_secret_never_in_logs(http, capsys, tmp_path):
    http.on("GET", "/open/v1/user_duration", lambda **k: {"resi_total_bean": 5})
    c = client(http)
    c.balance()
    out = capsys.readouterr().out + json.dumps(c.log, ensure_ascii=False)
    assert SECRET not in out and "tok-1" not in out and SECRET[-4:] not in out


def make_root(tmp_path):
    lib.write_json(tmp_path / "shared" / "clips" / "avatar_jobs.json", {"jobs": [
        {"stem": "AV-1-01", "unit": "1", "audio": "shared/audio/AV-1-01.mp3", "est": 10},
        {"stem": "AV-1-26", "unit": "1", "audio": "shared/audio/AV-1-26.mp3", "est": 14},
        {"stem": "AV-2-01", "unit": "2", "audio": "shared/audio/AV-2-01.mp3", "est": 9}]})
    (tmp_path / "shared" / "audio").mkdir(parents=True)
    for s, d in (("AV-1-01", 10.4), ("AV-1-26", 13.8), ("AV-2-01", 9.0)):
        (tmp_path / "shared" / "audio" / f"{s}.mp3").write_bytes(b"ID3" + s.encode())
        lib.write_json(tmp_path / "shared" / "audio" / f"{s}.json", {"duration": d})
    return tmp_path


def test_plan_counts_and_estimates_beans(tmp_path):
    root = make_root(tmp_path)
    (root / "shared" / "clips" / "raw").mkdir(parents=True)
    (root / "shared" / "clips" / "raw" / "AV-1-26.mp4").write_bytes(b"done")
    todo = chanjing_api.plan(root, unit="1")
    assert [j["stem"] for j in todo] == ["AV-1-01"]           # 已下载的跳过
    assert chanjing_api.estimate_beans(todo) == 22             # 10.4 秒 → 11 秒 × 2 蝉豆


def test_run_dry_makes_no_request(tmp_path, capsys):
    root = make_root(tmp_path)
    chanjing_api.run(root=root, unit="1", go=False, client=None)
    out = capsys.readouterr().out
    assert "2 段" in out and "未发请求" in out


def full_api(http):
    http.on("GET", "/open/v1/user_duration", lambda **k: {"resi_total_bean": 2000, "bean_day30": 0})
    http.on("GET", "/open/v1/list_common_dp", persons_page)
    http.on("GET", "/open/v1/common/create_upload_url",
            lambda params, **k: {"sign_url": "https://oss.example/" + params["name"], "file_id": "f-" + params["name"],
                                 "mime_type": "audio/mpeg"})
    for n in ("AV-1-01.mp3", "AV-1-26.mp3"):
        http.on("PUT", "https://oss.example/" + n, lambda **k: FakeResp(None))
    http.on("GET", "/open/v1/common/file_detail", lambda params, **k: {"id": params["id"], "status": 1})
    created = []
    http.on("POST", "/open/v1/create_video", lambda json, **k: created.append(json) or f"v-{len(created)}")
    http.on("GET", "/open/v1/video", lambda params, **k: {"id": params["id"], "queue_status": "completed", "video_url": "https://cdn/" + params["id"]})
    http.on("GET", "https://cdn/v-1", lambda **k: FakeResp(None, content=b"MP4-1"))
    http.on("GET", "https://cdn/v-2", lambda **k: FakeResp(None, content=b"MP4-2"))
    return created


def test_run_go_uploads_creates_downloads_and_logs(tmp_path, http):
    root = make_root(tmp_path)
    created = full_api(http)
    chanjing_api.run(root=root, unit="1", go=True, client=client(http))
    raw = root / "shared" / "clips" / "raw"
    assert (raw / "AV-1-01.mp4").read_bytes() == b"MP4-1" and (raw / "AV-1-26.mp4").read_bytes() == b"MP4-2"
    assert [c["audio"]["file_id"] for c in created] == ["f-AV-1-01.mp3", "f-AV-1-26.mp3"]
    log = lib.read_json(raw / "AV-1-01.api.json")
    assert log["video_id"] == "v-1" and SECRET not in json.dumps(log) and "tok-1" not in json.dumps(log)


def test_run_go_stops_before_spending_when_balance_low(tmp_path, http):
    root = make_root(tmp_path)
    created = full_api(http)
    http.on("GET", "/open/v1/user_duration", lambda **k: {"resi_total_bean": 20, "bean_day30": 0})
    with pytest.raises(RuntimeError, match="余额不足"):
        chanjing_api.run(root=root, unit="1", go=True, client=client(http))
    assert created == [] and "/open/v1/common/create_upload_url" not in http.paths()


def test_pick_voice_skips_meaningless_names():
    lst = [{"id": "a1", "name": "", "lang": "zh"}, {"id": "a2", "name": "voice_0032", "lang": "zh"},
           {"id": "a3", "name": "Emma", "lang": "en", "gender": "female"},
           {"id": "a4", "name": "温柔知性女声", "lang": "zh", "gender": "female"}]
    assert chanjing_api.pick_voice(lst)["id"] == "a4"
    with pytest.raises(LookupError):
        chanjing_api.pick_voice([{"id": "x", "name": "123"}])


def test_check_url(http):
    http.on("GET", "https://cdn/ok.mp4", lambda **k: FakeResp(None, content=b"x" * 2048))
    http.on("GET", "https://cdn/empty.mp4", lambda **k: FakeResp(None, content=b""))
    http.on("GET", "https://cdn/404.mp4", lambda **k: FakeResp(None, status=404))
    assert chanjing_api.check_url("https://cdn/ok.mp4", http) == {"http": 200, "bytes": 2048, "ok": True}
    assert chanjing_api.check_url("https://cdn/empty.mp4", http)["ok"] is False
    assert chanjing_api.check_url("https://cdn/404.mp4", http)["ok"] is False


def test_verify_tts_to_video_chain(http, tmp_path):
    http.on("GET", "/open/v1/list_common_audio", lambda params, **k: {"list": [
        {"id": "m0", "name": "", "lang": "zh"}, {"id": "m1", "name": "新闻女声", "lang": "zh", "gender": "female"}]})
    http.on("POST", "/open/v1/create_audio_task", lambda json, **k: {"task_id": "t-1"})
    http.on("POST", "/open/v1/audio_task_state",
            lambda json, **k: {"status": 9, "full": {"url": "https://cdn/a.mp3", "duration": 4.6}})
    http.on("GET", "/open/v1/list_common_dp", lambda params, **k: {"list": [
        {"id": "p-0", "name": "", "figures": [{"type": "whole_body", "width": 1080, "height": 1920}]},
        {"id": "p-1", "name": "晓洁", "figures": []},
        {"id": "p-jj", "name": "露萍-教师", "gender": "female", "figures": [{"type": "circle_view", "width": 1080, "height": 1080},
                                                    {"type": "whole_body", "width": 1080, "height": 1920}]}],
        "page_info": {"page": 1, "total_page": 9}})
    sent = []
    http.on("POST", "/open/v1/create_video", lambda json, **k: sent.append(json) or "v-77")
    http.on("GET", "/open/v1/video", lambda params, **k: {"id": "v-77", "queue_status": "completed",
                                                          "video_url": "https://cdn/v.mp4", "duration": 5})
    http.on("GET", "https://cdn/a.mp3", lambda **k: FakeResp(None, content=b"a" * 4000))
    http.on("GET", "https://cdn/v.mp4", lambda **k: FakeResp(None, content=b"v" * 90000))
    rep = chanjing_api.verify(client(http), out_dir=tmp_path)
    body = sent[0]
    assert body["audio"] == {"type": "audio", "wav_url": "https://cdn/a.mp3", "volume": 100}
    assert body["person"] == {"id": "p-jj", "figure_type": "whole_body", "width": 1080, "height": 1920}
    assert body["screen_width"] == 1080 and body["screen_height"] == 1920 and "canvas" not in body
    assert rep["passed"] is True and rep["voice"]["id"] == "m1" and rep["video_id"] == "v-77"
    assert abs(rep["checks"]["duration_diff"] - 0.4) < 1e-6
    saved = (tmp_path / rep["file"]).read_text(encoding="utf-8")
    assert SECRET not in saved and "tok-1" not in saved and "trace_id" in saved


def test_verify_resume_does_not_resubmit_tts(http, tmp_path):
    """TTS 已经成功时，用原任务号续跑：不再调用 create_audio_task。"""
    http.on("POST", "/open/v1/audio_task_state",
            lambda json, **k: {"status": 9, "full": {"url": "https://cdn/a.mp3", "duration": 3.3}})
    http.on("GET", "/open/v1/list_common_dp", lambda params, **k: {"list": [
        {"id": "p-2", "name": "露萍-教师", "gender": "female", "figures": [{"type": "whole_body", "width": 1080, "height": 1920}]}]})
    http.on("POST", "/open/v1/create_video", lambda json, **k: "v-8")
    http.on("GET", "/open/v1/video", lambda params, **k: {"queue_status": "completed", "video_url": "https://cdn/v.mp4", "duration": 3})
    http.on("GET", "https://cdn/a.mp3", lambda **k: FakeResp(None, content=b"a" * 10))
    http.on("GET", "https://cdn/v.mp4", lambda **k: FakeResp(None, content=b"v" * 10))
    rep = chanjing_api.verify(client(http), out_dir=tmp_path, resume_task="t-old", voice={"id": "m1", "name": "带货小芸", "gender": "female"})
    assert "/open/v1/create_audio_task" not in http.paths() and "/open/v1/list_common_audio" not in http.paths()
    assert rep["audio_task_id"] == "t-old" and rep["passed"] is True


def test_pick_person_from_page_one():
    lst = [{"id": "a", "name": "", "figures": [{"type": "whole_body"}]}, {"id": "b", "name": "晓洁", "figures": []},
           {"id": "c", "name": "海城-商务", "figures": [{"type": "sit_body"}, {"type": "whole_body"}]}]
    p, f = chanjing_api.pick_person(lst)
    assert p["id"] == "c" and f["type"] == "whole_body"


def test_pick_person_matches_voice_gender():
    """音色是女声，就不能配男性形象（验收曾把女声配给了男性“文昊”）。"""
    lst = [{"id": "m", "name": "文昊", "gender": "male", "figures": [{"type": "sit_body"}]},
           {"id": "f", "name": "晓洁", "gender": "female", "figures": [{"type": "whole_body"}]}]
    assert chanjing_api.pick_person(lst, gender="female")[0]["id"] == "f"
    assert chanjing_api.pick_person(lst, gender="male")[0]["id"] == "m"
    with pytest.raises(LookupError):
        chanjing_api.pick_person(lst[:1], gender="female")


def test_verify_person_gender_follows_voice(http, tmp_path):
    http.on("POST", "/open/v1/audio_task_state",
            lambda json, **k: {"status": 9, "full": {"url": "https://cdn/a.mp3", "duration": 3.3}})
    http.on("GET", "/open/v1/list_common_dp", lambda params, **k: {"list": [
        {"id": "m", "name": "文昊", "gender": "male", "figures": [{"type": "sit_body", "width": 1080, "height": 1920}]},
        {"id": "f", "name": "晓洁", "gender": "female", "figures": [{"type": "whole_body", "width": 1080, "height": 1920}]}]})
    sent = []
    http.on("POST", "/open/v1/create_video", lambda json, **k: sent.append(json) or "v-9")
    http.on("GET", "/open/v1/video", lambda params, **k: {"queue_status": "completed", "video_url": "https://cdn/v.mp4", "duration": 3})
    http.on("GET", "https://cdn/a.mp3", lambda **k: FakeResp(None, content=b"a"))
    http.on("GET", "https://cdn/v.mp4", lambda **k: FakeResp(None, content=b"v"))
    rep = chanjing_api.verify(client(http), out_dir=tmp_path, resume_task="t", voice={"id": "v1", "name": "带货小芸", "gender": "female"})
    assert sent[0]["person"]["id"] == "f" and rep["person"]["gender"] == "female"


def test_video_payload_solid_bg_color():
    fig = {"type": "whole_body", "width": 1080, "height": 1920}
    p = chanjing_api.video_payload("p", fig, "f", bg_color="#15263D")
    assert p["person"]["is_remove_bg"] is True and p["bg_color"] == "#15263D"
    assert "is_remove_bg" not in chanjing_api.video_payload("p", fig, "f")["person"]


def test_course_person_defaults():
    assert chanjing_api.PERSON == "思妍-教育" and chanjing_api.PERSON_GENDER == "female"   # 2026-10-18 用户最终确定思妍-教育


def test_run_uses_panel_bg_and_checks_gender(tmp_path, http):
    root = make_root(tmp_path)
    lib.write_json(root / "data" / "brand.json", {"panel": "#FFFFFF", "teacher_bg": "#15263D"})
    created = full_api(http)
    chanjing_api.run(root=root, unit="1", go=True, client=client(http))
    assert all(c["bg_color"] == "#15263D" and c["person"]["is_remove_bg"] for c in created)


def test_run_refuses_wrong_gender(tmp_path, http):
    root = make_root(tmp_path)
    created = full_api(http)
    http.on("GET", "/open/v1/list_common_dp", lambda params, **k: {"list": [
        {"id": "p-m", "name": chanjing_api.PERSON, "gender": "male", "figures": [{"type": "whole_body", "width": 1080, "height": 1920}]}]})
    with pytest.raises(RuntimeError, match="性别"):
        chanjing_api.run(root=root, unit="1", go=True, client=client(http))
    assert created == []


def test_rerun_after_timeout_resumes_same_task(tmp_path, http):
    """提交后等待超时：重跑不能再提交一次（会重复扣蝉豆），要接着等原任务。"""
    root = make_root(tmp_path)
    created = full_api(http)
    state = {"timeout": True}

    def video(params, **k):
        if state["timeout"]:
            raise TimeoutError("等待超时")
        return {"id": params["id"], "queue_status": "completed", "video_url": "https://cdn/" + params["id"]}
    http.on("GET", "/open/v1/video", video)
    with pytest.raises(TimeoutError):
        chanjing_api.run(root=root, unit="1", only="AV-1-01", go=True, client=client(http))
    pend = root / "shared" / "clips" / "raw" / "AV-1-01.pending.json"
    assert lib.read_json(pend)["video_id"] == "v-1"
    state["timeout"] = False
    chanjing_api.run(root=root, unit="1", only="AV-1-01", go=True, client=client(http))
    assert len(created) == 1                                         # 没有重复提交
    assert (root / "shared" / "clips" / "raw" / "AV-1-01.mp4").read_bytes() == b"MP4-1" and not pend.exists()


def test_verify_requires_go(capsys, monkeypatch):
    """验收会扣蝉豆：命令行不加 --go 只说明会做什么，不发请求。
    测试里禁止读取真实凭证：闸门缺失时测试直接失败，绝不打到真实接口（曾因此误扣 5 蝉豆）。"""
    def no_real_client(*a, **k):
        raise AssertionError("测试不得创建真实蝉镜客户端")
    monkeypatch.setattr(chanjing_api.Client, "from_env", classmethod(lambda cls: no_real_client()))
    chanjing_api.main(["verify"])
    assert "未加 --go" in capsys.readouterr().out


def test_download_retries_after_broken_connection(tmp_path, http):
    """大文件下载中途断线：自动重下，不让整次生成失败（2026-10-16 109 秒讲师视频下到 18 MB 断开）。"""
    tries = []

    class Broken(FakeResp):
        def iter_content(self, chunk_size=1):
            yield b"half"
            raise ConnectionError("Connection broken: IncompleteRead")

    http.on("GET", "https://cdn/big", lambda **k: tries.append(1) or (Broken(None) if len(tries) == 1 else FakeResp(None, content=b"FULL")))
    dst = client(http).download("https://cdn/big", tmp_path / "big.mp4")
    assert dst.read_bytes() == b"FULL" and len(tries) == 2
    assert not (tmp_path / "big.mp4.part").exists()


def test_download_gives_up_after_retries(tmp_path, http):
    class Broken(FakeResp):
        def iter_content(self, chunk_size=1):
            raise ConnectionError("Connection broken")
    http.on("GET", "https://cdn/bad", lambda **k: Broken(None))
    with pytest.raises(ConnectionError):
        client(http).download("https://cdn/bad", tmp_path / "bad.mp4")
    assert not (tmp_path / "bad.mp4").exists()
