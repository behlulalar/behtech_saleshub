"""NVIDIA Nemotron istemcisi: hata sınıflandırma, yeniden deneme, kayıt (sahte SDK, ağ yok)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)

from agent import nvidia_client as nc
from config import settings

REQ = httpx.Request("POST", "https://integrate.api.nvidia.com/v1/chat/completions")


def _resp(status: int, headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status, request=REQ, headers=headers or {})


class FakeDb:
    def commit(self) -> None:  # noqa: D401
        pass


class Recorder:
    """create_run / append_run_step / finish_* yerine geçen kayıtçı (veritabanı gerekmez)."""

    def __init__(self) -> None:
        self.run = SimpleNamespace(id=7, model=None, status="running", steps=[], error_code=None, output=None, tokens_total=None)
        self.input_data = None
        self.provider = None

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def create_run(db, **kw):
            self.input_data = kw["input_data"]
            self.provider = kw["provider"]
            self.run.model = kw["model"]
            return self.run

        def append_step(db, run, step):
            run.steps.append(step)

        def ok(db, run, *, output_data=None, tokens_prompt=None, tokens_completion=None, tokens_total=None, duration_ms=None):
            run.status = "success"
            run.output = output_data
            run.tokens_total = tokens_total

        def failed(db, run, *, error_code, duration_ms=None, output_data=None, **_):
            run.status = "failed"
            run.error_code = error_code
            run.output = output_data

        monkeypatch.setattr(nc, "create_run", create_run)
        monkeypatch.setattr(nc, "append_run_step", append_step)
        monkeypatch.setattr(nc, "finish_run_success", ok)
        monkeypatch.setattr(nc, "finish_run_failed", failed)


def _fake_sdk(*outcomes):
    """Sırayla dönen sonuçlar/istisnalar. Bir Exception ise fırlatılır."""
    queue = list(outcomes)
    calls = {"n": 0}

    def create(**kwargs):
        calls["n"] += 1
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return sdk, calls


def _ok_response(model: str = "nvidia/nemotron-3-ultra-550b-a55b", text: str = "pong"):
    return SimpleNamespace(
        model=model,
        choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=3, total_tokens=15),
    )


@pytest.fixture(autouse=True)
def fast_and_configured(monkeypatch):
    monkeypatch.setattr(nc, "MIN_INTERVAL_SEC", 0.0)
    monkeypatch.setattr(nc.time, "sleep", lambda _s: None)
    monkeypatch.setattr(settings, "nvidia_api_key", "nvapi-TEST-KEY-NOT-REAL")
    monkeypatch.setattr(settings, "nvidia_max_retries", 2)


# --- sınıflandırma ---


@pytest.mark.parametrize(
    "exc, code, status, retryable",
    [
        (RateLimitError("x", response=_resp(429), body=None), "nvidia_rate_limited", 429, True),
        (AuthenticationError("x", response=_resp(401), body=None), "nvidia_auth_failed", 401, False),
        (PermissionDeniedError("x", response=_resp(403), body=None), "nvidia_forbidden", 403, False),
        (NotFoundError("x", response=_resp(404), body=None), "nvidia_not_found", 404, False),
        (BadRequestError("x", response=_resp(400), body=None), "nvidia_bad_request", 400, False),
        (InternalServerError("x", response=_resp(503), body=None), "nvidia_server_error", 503, True),
        (APITimeoutError(request=REQ), "nvidia_timeout", None, True),
        (APIConnectionError(request=REQ), "nvidia_connection", None, True),
        (RuntimeError("boom"), "nvidia_error", None, False),
    ],
)
def test_classify_error(exc, code, status, retryable):
    got_code, got_status, message, got_retryable = nc.classify_error(exc)
    assert (got_code, got_status, got_retryable) == (code, status, retryable)
    assert message


def test_error_message_never_leaks_the_key():
    exc = AuthenticationError("Invalid key nvapi-SECRET-VALUE", response=_resp(401), body={"key": "nvapi-SECRET-VALUE"})
    _, _, message, _ = nc.classify_error(exc)
    assert "nvapi" not in message and "SECRET" not in message


def test_retry_after_header_is_honoured_and_capped():
    assert nc._retry_delay(RateLimitError("x", response=_resp(429, {"retry-after": "3"}), body=None), 1) == 3.0
    assert nc._retry_delay(RateLimitError("x", response=_resp(429, {"retry-after": "999"}), body=None), 1) == nc.MAX_RETRY_AFTER_SEC
    assert nc._retry_delay(RateLimitError("x", response=_resp(429), body=None), 2) == 4.0


# --- çağrı ve kayıt ---


def test_success_records_returned_model_tokens_and_no_prompt_content(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    sdk, calls = _fake_sdk(_ok_response(model="nvidia/nemotron-3-ultra-550b-a55b-RETURNED"))

    result = nc.chat(
        FakeDb(),
        org_id=1,
        requested_by=1,
        purpose="nvidia_test",
        messages=[{"role": "user", "content": "SECRET-PROMPT-WITH-CUSTOMER-NAME"}],
        record_output_preview=True,
        client=sdk,
    )

    assert result.text == "pong" and calls["n"] == 1 and result.attempts == 1
    assert result.model_returned == "nvidia/nemotron-3-ultra-550b-a55b-RETURNED"
    assert rec.run.model == "nvidia/nemotron-3-ultra-550b-a55b-RETURNED"  # kayıtta API'nin döndürdüğü ad
    assert rec.provider == "nvidia" and rec.run.status == "success" and rec.run.tokens_total == 15
    assert "SECRET-PROMPT" not in json.dumps(rec.input_data)  # istek içeriği kaydedilmez
    assert rec.input_data["messages"] == 1 and rec.input_data["chars"] == len("SECRET-PROMPT-WITH-CUSTOMER-NAME")
    assert rec.run.output["preview"] == "pong"


def test_preview_is_not_stored_unless_requested(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    sdk, _ = _fake_sdk(_ok_response(text="gizli cevap"))
    nc.chat(FakeDb(), org_id=1, requested_by=1, purpose="agent_x", messages=[{"role": "user", "content": "a"}], client=sdk)
    assert rec.run.output["preview"] is None


def test_retries_on_rate_limit_then_succeeds(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    sdk, calls = _fake_sdk(RateLimitError("x", response=_resp(429, {"retry-after": "0"}), body=None), _ok_response())

    result = nc.chat(FakeDb(), org_id=1, requested_by=1, purpose="nvidia_test", messages=[{"role": "user", "content": "a"}], client=sdk)

    assert result.attempts == 2 and calls["n"] == 2
    assert [s["ok"] for s in rec.run.steps] == [False, True]
    assert rec.run.steps[0]["code"] == "nvidia_rate_limited"


def test_gives_up_after_max_retries_and_records_failure(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    errs = [RateLimitError("x", response=_resp(429), body=None) for _ in range(3)]
    sdk, calls = _fake_sdk(*errs)

    with pytest.raises(nc.NvidiaCallError) as info:
        nc.chat(FakeDb(), org_id=1, requested_by=1, purpose="nvidia_test", messages=[{"role": "user", "content": "a"}], client=sdk)

    assert calls["n"] == 3  # 1 deneme + 2 yeniden deneme
    assert info.value.code == "nvidia_rate_limited" and info.value.status_code == 429 and info.value.run_id == 7
    assert rec.run.status == "failed" and rec.run.error_code == "nvidia_rate_limited"


def test_non_retryable_error_is_not_retried(monkeypatch):
    rec = Recorder()
    rec.install(monkeypatch)
    sdk, calls = _fake_sdk(AuthenticationError("x", response=_resp(401), body=None), _ok_response())

    with pytest.raises(nc.NvidiaCallError) as info:
        nc.chat(FakeDb(), org_id=1, requested_by=1, purpose="nvidia_test", messages=[{"role": "user", "content": "a"}], client=sdk)

    assert calls["n"] == 1 and info.value.code == "nvidia_auth_failed"


def test_not_configured_raises_before_any_record(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "  ")
    rec = Recorder()
    rec.install(monkeypatch)
    with pytest.raises(nc.NvidiaNotConfiguredError):
        nc.chat(FakeDb(), org_id=1, requested_by=1, purpose="nvidia_test", messages=[], client=_fake_sdk()[0])
    assert rec.provider is None  # hiçbir kayıt oluşmadı


def test_agent_calls_skip_reasoning_headroom_when_thinking_is_off(monkeypatch):
    seen = {}
    sdk, _ = _fake_sdk(_ok_response())
    orig = sdk.chat.completions.create

    def spy(**kw):
        seen.update(kw)
        return orig(**kw)

    sdk.chat.completions.create = spy
    Recorder().install(monkeypatch)
    monkeypatch.setattr(settings, "nvidia_agent_enable_thinking", False)
    monkeypatch.setattr(settings, "nvidia_enable_thinking", True)  # asistan ayarı ajanı etkilemez
    nc.chat(FakeDb(), org_id=1, requested_by=None, purpose="t", messages=[{"role": "user", "content": "x"}], max_tokens=200, client=sdk)
    assert seen["max_tokens"] == 200 and seen["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}


def test_agent_thinking_can_be_turned_back_on(monkeypatch):
    seen = {}
    sdk, _ = _fake_sdk(_ok_response())
    orig = sdk.chat.completions.create
    sdk.chat.completions.create = lambda **kw: (seen.update(kw), orig(**kw))[1]
    Recorder().install(monkeypatch)
    monkeypatch.setattr(settings, "nvidia_agent_enable_thinking", True)
    nc.chat(FakeDb(), org_id=1, requested_by=None, purpose="t", messages=[{"role": "user", "content": "x"}], max_tokens=200, client=sdk)
    assert seen["max_tokens"] == 200 + nc.REASONING_HEADROOM_TOKENS and seen["extra_body"] is None
