"""Asistanın yapay zekâ sağlayıcısı seçimi (OpenAI / Azure / NVIDIA Nemotron)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai import llm_client, llm_config
from ai import router as ai_router
from config import settings
from database import AppSetting, Base


_REAL_STORED_PROVIDER = llm_config._stored_provider


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name, value in {
        "openai_api_key": "", "azure_openai_endpoint": "", "azure_openai_api_key": "", "azure_openai_deployment_chat": "",
        "nvidia_api_key": "", "ai_provider": "openai", "ai_openai_assistant_only": True,
    }.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: None)
    llm_config.reset_provider_cache()


def test_nothing_configured_means_not_configured():
    assert llm_config.ai_is_configured() is False
    with pytest.raises(RuntimeError):
        llm_config.active_provider()
    with pytest.raises(llm_client.AiNotConfiguredError):
        settings.ai_enabled = True
        try:
            llm_client.assert_llm_configured()
        finally:
            settings.ai_enabled = False


def test_nvidia_only_is_configured_and_used(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    assert llm_config.ai_is_configured() is True
    assert llm_config.provider_and_model() == ("nvidia", settings.nvidia_model)


def test_priority_is_stored_choice_then_env_then_nvidia(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(settings, "openai_api_key", "o")
    assert llm_config.active_provider() == "openai"  # ortam değişkeni bilerek AI_PROVIDER=openai yazılmış
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: "nvidia")
    assert llm_config.active_provider() == "nvidia"  # sahibin seçimi öncelikli
    monkeypatch.setattr(settings, "ai_provider", "")
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: None)
    assert llm_config.active_provider() == "nvidia"  # açık seçim yoksa NVIDIA


def test_default_provider_is_nvidia_not_openai():
    from config import Settings

    assert Settings.model_fields["ai_provider"].default == "nvidia"


def test_openai_is_never_picked_as_a_silent_fallback(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o")
    monkeypatch.setattr(settings, "azure_openai_endpoint", "https://x.openai.azure.com")
    monkeypatch.setattr(settings, "azure_openai_api_key", "a")
    monkeypatch.setattr(settings, "azure_openai_deployment_chat", "dep1")
    monkeypatch.setattr(settings, "ai_provider", "nvidia")
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: "nvidia")
    # NVIDIA seçili ama anahtarı yok: OpenAI/Azure'a sessizce geçmek yerine çalışmaz.
    with pytest.raises(RuntimeError):
        llm_config.active_provider("assistant")
    with pytest.raises(RuntimeError):
        llm_config.active_provider("background")


def test_stored_choice_survives_a_db_error(monkeypatch):
    import database

    state = {"down": False}

    class FlakySession:
        def __init__(self):
            if state["down"]:
                raise RuntimeError("db down")

        def query(self, *_a):
            row = SimpleNamespace(value="nvidia")
            return SimpleNamespace(filter=lambda *_a: SimpleNamespace(first=lambda: row))

        def close(self):
            pass

    monkeypatch.setattr(database, "SessionLocal", FlakySession)
    llm_config.reset_provider_cache()
    assert _REAL_STORED_PROVIDER() == "nvidia"
    state["down"] = True
    llm_config._cache["at"] = 0.0  # önbellek süresi doldu
    assert _REAL_STORED_PROVIDER() == "nvidia"  # veritabanı hatasında son seçim korunur
    llm_config.reset_provider_cache()


def test_azure_keeps_its_old_model_name_and_label(monkeypatch):
    monkeypatch.setattr(settings, "azure_openai_endpoint", "https://x.openai.azure.com")
    monkeypatch.setattr(settings, "azure_openai_api_key", "a")
    monkeypatch.setattr(settings, "azure_openai_deployment_chat", "dep1")
    monkeypatch.setattr(settings, "ai_provider", "azure")  # Azure da yalnızca açıkça seçilince
    assert llm_config.provider_and_model() == ("azure_openai", "dep1")


def test_nvidia_client_uses_nvidia_base_url(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    seen = {}

    class FakeOpenAI:
        def __init__(self, **kw):
            seen.update(kw)

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)
    llm_client._openai_client()
    assert seen["base_url"] == settings.nvidia_base_url.strip() and seen["api_key"] == "k"


def test_tool_call_response_is_normalised_for_any_provider(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(settings, "ai_enabled", True)
    fn = SimpleNamespace(name="search_leads", arguments='{"query": "x"}')
    msg = SimpleNamespace(content=None, tool_calls=[SimpleNamespace(id="c1", function=fn)])
    response = SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=SimpleNamespace(prompt_tokens=1, completion_tokens=2, total_tokens=3))
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: response)))
    monkeypatch.setattr(llm_client, "_openai_client", lambda: client)
    message, usage = llm_client.chat_completion_messages_with_tools(messages=[], tools=[])
    assert message["tool_calls"][0]["function"] == {"name": "search_leads", "arguments": '{"query": "x"}'} and usage["total_tokens"] == 3


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[AppSetting.__table__])
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def test_set_provider_rejects_unconfigured_and_persists_configured(db, monkeypatch):
    with pytest.raises(HTTPException) as info:
        ai_router.set_ai_provider(ai_router.ProviderChoice(provider="nvidia"), db=db, _user=None)
    assert info.value.status_code == 400
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    out = ai_router.set_ai_provider(ai_router.ProviderChoice(provider="nvidia"), db=db, _user=None)
    assert db.query(AppSetting).one().value == "nvidia"
    assert {p["id"]: p["configured"] for p in out["providers"]} == {"openai": False, "azure": False, "nvidia": True}


def test_providers_payload_lists_all_three_without_secrets(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "super-secret")
    payload = ai_router.get_ai_providers(_user=None)
    assert [p["id"] for p in payload["providers"]] == ["openai", "azure", "nvidia"]
    assert "super-secret" not in str(payload)


def test_openai_only_serves_the_assistant_while_background_uses_nvidia(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o")
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: "openai")
    assert llm_config.active_provider("assistant") == "openai"
    assert llm_config.active_provider("background") == "nvidia"
    assert llm_config.provider_and_model("background")[0] == "nvidia"


def test_background_never_falls_back_to_openai(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o")
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: "openai")
    with pytest.raises(RuntimeError):  # sabah e-postası vb. NVIDIA yoksa çalışmaz, OpenAI'a geçmez
        llm_config.active_provider("background")


def test_assistant_only_switch_off_restores_old_behaviour(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o")
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(settings, "ai_openai_assistant_only", False)
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: "openai")
    assert llm_config.active_provider("background") == "openai"
    assert llm_config.diagnosis_openai_available() is True


def test_diagnosis_openai_is_off_while_openai_is_assistant_only(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o")
    assert llm_config.diagnosis_openai_available() is False


def test_background_client_and_generic_calls_use_nvidia_not_openai(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o")
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(llm_config, "_stored_provider", lambda: "openai")
    seen = {}

    class FakeOpenAI:
        def __init__(self, **kw):
            seen.update(kw)
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kw):
            seen["model"] = kw["model"]
            msg = SimpleNamespace(content="özet")
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=None)

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)
    text, _ = llm_client.chat_completion(system="s", user="u")  # e-posta/lead özeti/mesaj önerisi yolu
    assert text == "özet" and seen["base_url"] == settings.nvidia_base_url.strip() and seen["model"] == settings.nvidia_model
    seen.clear()
    llm_client._openai_client()  # asistan yolu: sahibin seçimi (OpenAI)
    assert "base_url" not in seen and seen["api_key"] == "o"


def test_nvidia_gets_reasoning_headroom_but_openai_keeps_the_base_budget(monkeypatch):
    monkeypatch.setattr(settings, "ai_max_output_tokens", 600)
    assert llm_client._output_budget("nvidia") == 600 + llm_client._REASONING_HEADROOM_TOKENS
    assert llm_client._output_budget("openai") == 600 and llm_client._output_budget("azure_openai") == 600


def test_generic_completion_sends_the_nvidia_budget_and_reports_finish_reason(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(settings, "ai_enabled", True)
    seen = {}

    def create(**kw):
        seen.update(kw)
        msg = SimpleNamespace(content="Cevap.")
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")], usage=None)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(llm_client, "_openai_client", lambda scope="assistant": client)
    text, usage = llm_client.chat_completion(system="s", user="u")
    assert text == "Cevap." and usage["finish_reason"] == "stop"
    assert seen["max_tokens"] > settings.ai_max_output_tokens


def _tools_client(responses, seen):
    queue = list(responses)

    def create(**kw):
        seen.append(kw)
        return queue.pop(0)

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def _resp(content, finish, tool_calls=None, tokens=10):
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    usage = SimpleNamespace(prompt_tokens=tokens, completion_tokens=tokens, total_tokens=2 * tokens)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason=finish)], usage=usage)


def test_nvidia_thinking_can_be_turned_off_and_openai_never_gets_the_flag(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_enable_thinking", False)
    assert llm_client._nvidia_extra("nvidia") == {"chat_template_kwargs": {"enable_thinking": False}}
    assert llm_client._nvidia_extra("openai") is None
    monkeypatch.setattr(settings, "nvidia_enable_thinking", True)
    assert llm_client._nvidia_extra("nvidia") is None


def test_answer_cut_off_while_thinking_is_retried_once_without_thinking(monkeypatch):
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(settings, "nvidia_enable_thinking", True)
    monkeypatch.setattr(llm_client, "provider_and_model", lambda scope="assistant": ("nvidia", "m"))
    seen: list[dict] = []
    client = _tools_client([_resp("", "length", tokens=1000), _resp("Bugün Alaz'ı ara.", "stop")], seen)
    monkeypatch.setattr(llm_client, "_openai_client", lambda scope="assistant": client)
    msg, usage = llm_client.chat_completion_messages_with_tools(messages=[{"role": "user", "content": "x"}], tools=[])
    assert msg["content"] == "Bugün Alaz'ı ara." and len(seen) == 2
    assert seen[0]["extra_body"] is None and seen[1]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
    assert usage["total_tokens"] == 2000 + 20  # iki çağrının jetonları da sayılır


def test_normal_answers_and_tool_calls_are_not_retried(monkeypatch):
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "nvidia_api_key", "k")
    monkeypatch.setattr(llm_client, "provider_and_model", lambda scope="assistant": ("nvidia", "m"))
    seen: list[dict] = []
    call = SimpleNamespace(id="1", function=SimpleNamespace(name="count_leads", arguments="{}"))
    client = _tools_client([_resp(None, "tool_calls", tool_calls=[call])], seen)
    monkeypatch.setattr(llm_client, "_openai_client", lambda scope="assistant": client)
    msg, _ = llm_client.chat_completion_messages_with_tools(messages=[{"role": "user", "content": "x"}], tools=[])
    assert msg["tool_calls"][0]["function"]["name"] == "count_leads" and len(seen) == 1


def test_providers_carry_short_model_names(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_model", "nvidia/nemotron-3.5-super-vl-120b-a12b")
    by_id = {p["id"]: p for p in llm_config.available_providers()}
    assert by_id["nvidia"]["label"] == "NVIDIA"
    assert by_id["nvidia"]["model_short"] == "Nemotron 3.5 Super"
    assert by_id["nvidia"]["model"] == "nvidia/nemotron-3.5-super-vl-120b-a12b"


def test_unknown_model_short_name_drops_org_prefix():
    assert llm_config.model_short_name("acme/some-model-7b") == "some-model-7b"
    assert llm_config.model_short_name("") == ""
