import pytest
import requests

from routing.services import http
from routing.services.errors import ProviderRateLimited, ProviderRejected, UpstreamError


class Resp:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError
        return self._body


def patch(monkeypatch, *responses):
    seq, calls = list(responses), []

    def fake(method, url, **kw):
        calls.append(url)
        r = seq.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(http.requests, "request", fake)
    return calls


def call():
    return http.request_json("GET", "https://x.test/?api_key=SECRET", provider="P")


def test_success(monkeypatch):
    patch(monkeypatch, Resp(200, {"ok": 1}))
    assert call() == {"ok": 1}


def test_rate_limit_not_retried(monkeypatch):
    calls = patch(monkeypatch, Resp(429))
    with pytest.raises(ProviderRateLimited):
        call()
    assert len(calls) == 1


def test_retry_once_on_5xx_then_succeed(monkeypatch):
    calls = patch(monkeypatch, Resp(503), Resp(200, {"ok": 1}))
    assert call() == {"ok": 1} and len(calls) == 2


def test_5xx_twice_fails(monkeypatch):
    patch(monkeypatch, Resp(500), Resp(500))
    with pytest.raises(UpstreamError):
        call()


def test_timeout_maps_to_upstream_without_leaking_key(monkeypatch):
    patch(monkeypatch, requests.Timeout("SECRET"), requests.Timeout("SECRET"))
    with pytest.raises(UpstreamError) as e:
        call()
    assert "SECRET" not in e.value.message


def test_4xx_is_rejected_not_retried(monkeypatch):
    calls = patch(monkeypatch, Resp(400))
    with pytest.raises(ProviderRejected):
        call()
    assert len(calls) == 1


def test_bad_json(monkeypatch):
    patch(monkeypatch, Resp(200, None))
    with pytest.raises(UpstreamError):
        call()
