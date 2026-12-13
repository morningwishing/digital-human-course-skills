"""全局测试防护：禁止任何测试发出真实 HTTP 请求（防止误调付费接口——曾因测试误触发蝉镜验收扣 5 蝉豆）。
需要联网的只有 slow 测试里的 npx（子进程，不经 requests），不受影响。"""
import pytest
import requests


@pytest.fixture(autouse=True)
def _block_real_http(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("测试中禁止真实 HTTP 请求（请用假的 http 对象或 monkeypatch）")
    monkeypatch.setattr(requests.Session, "request", blocked)
    monkeypatch.setattr(requests, "request", blocked)
    for name in ("get", "post", "put"):
        monkeypatch.setattr(requests, name, blocked)
