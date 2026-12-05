"""Tavily istemcisi: ayrıştırma, hata sınıfları, yeniden deneme, anahtar güvenliği (sahte HTTP, ağ yok)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest

from agent import tavily_client as tc
from config import settings


class FakeDb:
    def commit(self) -> None:
        pass


class Recorder:
    def __init__(self) -> None:
        self.run = SimpleNamespace(id=3, status="running", steps=[], error_code=None, output=None)
        self.input_data = None
        self.provider = None

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def create_run(db, **kw):
            self.input_data, self.provider = kw["input_data"], kw["provider"]
            return self.run

        def ok(db, run, *, output_data=None, duration_ms=None, **_):
            run.status, run.output = "success", output_data

        def failed(db, run, *, error_code, output_data=None, **_):
            run.status, run.error_code, run.output = "failed", error_code, output_data

        monkeypatch.setattr(tc, "create_run", create_run)
        monkeypatch.setattr(tc, "append_run_step", lambda db, run, step: run.steps.append(step))
        monkeypatch.setattr(tc, "finish_run_success", ok)
        monkeypatch.setattr(tc, "finish_run_failed", failed)


def _client(*responses):
    """Sırayla dönen yanıtlar (httpx.Response) veya fırlatılacak istisnalar; çağrı kaydı tutar."""
    queue = list(responses)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def _ok(results=None, **extra):
    body = {"results": results if results is not None else [{"title": "T", "url": "https://x.com", "content": "c", "score": 0.9}]}
    body.update(extra)
    return httpx.Response(200, json=body)


@pytest.fixture(autouse=True)
def fast_and_configured(monkeypatch):
    monkeypatch.setattr(tc, "MIN_INTERVAL_SEC", 0.0)
    monkeypatch.setattr(tc.time, "sleep", lambda _s: None)
    monkeypatch.setattr(settings, "tavily_api_key", "tvly-TEST-KEY-NOT-REAL")


def test_success_parses_hits_and_records_credits(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    client, seen = _client(_ok(usage={"credits": 1}))

    out = tc.search(FakeDb(), org_id=1, requested_by=1, query="  Ali Berber Eskişehir  ", client=client)

    assert out.credits == 1 and len(out.hits) == 1 and out.hits[0].url == "https://x.com" and out.hits[0].score == 0.9
    assert rec.provider == "tavily" and rec.run.status == "success" and rec.run.output == {"results": 1, "credits": 1}
    sent = json.loads(seen[0].content)
    assert sent["query"] == "Ali Berber Eskişehir" and sent["search_depth"] == "basic" and sent["include_answer"] is False
    assert seen[0].headers["authorization"].startswith("Bearer ")


def test_credit_defaults_to_one_when_usage_missing(monkeypatch):
    Recorder().install(monkeypatch)
    client, _ = _client(_ok())
    assert tc.search(FakeDb(), org_id=1, requested_by=1, query="q", client=client).credits == 1


def test_results_without_url_are_dropped(monkeypatch):
    Recorder().install(monkeypatch)
    client, _ = _client(_ok(results=[{"title": "no url", "content": "x"}, {"title": "ok", "url": "https://a.com"}]))
    out = tc.search(FakeDb(), org_id=1, requested_by=1, query="q", client=client)
    assert [h.url for h in out.hits] == ["https://a.com"]


def test_key_never_stored_in_run_input(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    client, _ = _client(_ok())
    tc.search(FakeDb(), org_id=1, requested_by=1, query="q", client=client)
    assert "tvly" not in json.dumps(rec.input_data)


@pytest.mark.parametrize(
    "status, code, retried",
    [(401, "tavily_auth_failed", False), (403, "tavily_auth_failed", False), (432, "tavily_quota_exceeded", False), (400, "tavily_bad_request", False)],
)
def test_non_retryable_errors_are_not_retried(monkeypatch, status, code, retried):
    rec = Recorder()
    rec.install(monkeypatch)
    client, seen = _client(httpx.Response(status), _ok())
    with pytest.raises(tc.TavilyError) as info:
        tc.search(FakeDb(), org_id=1, requested_by=1, query="q", client=client)
    assert info.value.code == code and info.value.status_code == status and len(seen) == 1
    assert rec.run.status == "failed" and rec.run.error_code == code


def test_rate_limit_is_retried_then_succeeds(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    client, seen = _client(httpx.Response(429, headers={"retry-after": "0"}), _ok())
    out = tc.search(FakeDb(), org_id=1, requested_by=1, query="q", client=client)
    assert len(seen) == 2 and out.hits and [s["ok"] for s in rec.run.steps] == [False, True]


def test_server_error_and_timeout_exhaust_retries(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    client, seen = _client(httpx.Response(503), httpx.ReadTimeout("t"), httpx.Response(502))
    with pytest.raises(tc.TavilyError) as info:
        tc.search(FakeDb(), org_id=1, requested_by=1, query="q", client=client)
    assert len(seen) == 3 and info.value.code == "tavily_server_error"


def test_not_configured_raises_before_any_record(monkeypatch):
    monkeypatch.setattr(settings, "tavily_api_key", " ")
    rec = Recorder()
    rec.install(monkeypatch)
    with pytest.raises(tc.TavilyNotConfiguredError):
        tc.search(FakeDb(), org_id=1, requested_by=1, query="q")
    assert rec.provider is None
