import time

from config import settings

PROVIDERS = ("openai", "azure", "nvidia")
PROVIDER_LABELS = {"openai": "OpenAI", "azure": "Azure", "nvidia": "NVIDIA"}
# Arayüzde gösterilen kısa model adları; bilinmeyen model kimliğinde kuruluş öneki atılıp kimlik gösterilir.
MODEL_SHORT_NAMES = {
    "nvidia/nemotron-3.5-super-vl-120b-a12b": "Nemotron 3.5 Super",
    "nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 3 Ultra",
    "gpt-4o-mini": "GPT-4o mini",
    "gpt-4o": "GPT-4o",
}
# Kendiliğinden (yedek olarak) seçilebilecek sağlayıcılar. OpenAI/Azure ücretli: yalnızca sahip açıkça seçince
# (arayüzdeki seçici ya da .env'de bilerek yazılmış AI_PROVIDER / AI_BACKGROUND_PROVIDER) kullanılır.
AUTO_PROVIDERS = ("nvidia",)
_SETTING_KEY = "ai_chat_provider"
_CACHE_TTL_SEC = 5.0
_cache: dict[str, object] = {"value": None, "at": 0.0}


def uses_nvidia() -> bool:
    return bool(settings.nvidia_api_key.strip())


def provider_configured(name: str) -> bool:
    if name == "openai":
        return uses_openai_api()
    if name == "azure":
        return uses_azure_openai()
    if name == "nvidia":
        return uses_nvidia()
    return False


def _stored_provider() -> str | None:
    """Sahibin seçtiği sağlayıcı (kısa süreli önbellekli; veritabanı yoksa/hata varsa None)."""
    now = time.monotonic()
    if now - float(_cache["at"]) < _CACHE_TTL_SEC:
        return _cache["value"]  # type: ignore[return-value]
    value = None
    try:
        from database import AppSetting, SessionLocal

        db = SessionLocal()
        try:
            row = db.query(AppSetting).filter(AppSetting.key == _SETTING_KEY).first()
            value = row.value if row else None
        finally:
            db.close()
    except Exception:  # noqa: BLE001 — okunamazsa son bilinen seçim korunur (sessizce başka sağlayıcıya geçilmez)
        value = _cache["value"]
    _cache["value"], _cache["at"] = value, now
    return value


def reset_provider_cache() -> None:
    _cache["value"], _cache["at"] = None, 0.0


def _first_configured(order: tuple[str, ...] = PROVIDERS) -> str:
    for name in order:
        if provider_configured(name):
            return name
    raise RuntimeError("LLM not configured (OpenAI/Azure yedek olarak kullanılmaz; açıkça seçilmeli)")


def active_provider(scope: str = "assistant") -> str:
    """Kullanılacak sağlayıcı.

    scope="assistant": sahibin seçimi → AI_PROVIDER (varsayılan nvidia) → NVIDIA.
    scope="background" (sabah e-postası, lead özeti, mesaj önerisi...): AI_OPENAI_ASSISTANT_ONLY açıkken
    AI_BACKGROUND_PROVIDER (varsayılan nvidia) → NVIDIA; ikisi de yoksa çalışmaz.
    OpenAI/Azure hiçbir zaman yedek olarak seçilmez; yapılandırılmamış sağlayıcı da seçilmez.
    """
    if scope == "background" and settings.ai_openai_assistant_only:
        preferred = (settings.ai_background_provider or "").strip().lower()
        if preferred in PROVIDERS and provider_configured(preferred):
            return preferred
        return _first_configured(AUTO_PROVIDERS)
    for candidate in (_stored_provider(), (settings.ai_provider or "").strip().lower()):
        if candidate in PROVIDERS and provider_configured(candidate):
            return candidate
    return _first_configured(AUTO_PROVIDERS)


def provider_model_name(name: str) -> str:
    if name == "azure":
        return settings.azure_openai_deployment_chat.strip()
    if name == "nvidia":
        return settings.nvidia_model.strip()
    return settings.openai_chat_model.strip() or "gpt-4o-mini"


def model_short_name(model: str) -> str:
    model = model.strip()
    if not model:
        return ""
    return MODEL_SHORT_NAMES.get(model) or model.rsplit("/", 1)[-1]


def available_providers() -> list[dict]:
    out = []
    for n in PROVIDERS:
        model = provider_model_name(n)
        out.append(
            {
                "id": n,
                "label": PROVIDER_LABELS[n],
                "model": model,
                "model_short": model_short_name(model),
                "configured": provider_configured(n),
            }
        )
    return out


def uses_openai_api() -> bool:
    return bool(settings.openai_api_key.strip())


def uses_azure_openai() -> bool:
    return bool(
        settings.azure_openai_endpoint.strip()
        and settings.azure_openai_api_key.strip()
        and settings.azure_openai_deployment_chat.strip()
    )


def normalized_ai_provider() -> str:
    return (settings.ai_provider or "nvidia").strip().lower()


def ai_is_configured() -> bool:
    return any(provider_configured(n) for n in PROVIDERS)


def provider_and_model(scope: str = "assistant") -> tuple[str, str]:
    name = active_provider(scope)
    return ("azure_openai" if name == "azure" else name), provider_model_name(name)


def diagnosis_openai_available() -> bool:
    """DE-3 may call OpenAI only when key is present (never Azure) and OpenAI is not restricted to the assistant."""
    return uses_openai_api() and not settings.ai_openai_assistant_only


def diagnosis_provider_and_model() -> tuple[str, str]:
    """
    DE-3 diagnosis interpret: always OpenAI API + OPENAI_API_KEY.
    Azure credentials are ignored for this capability.
    """
    if not diagnosis_openai_available():
        raise RuntimeError("DE-3 requires OpenAI (OPENAI_API_KEY)")
    override = settings.ai_diagnosis_model.strip()
    model = override or settings.openai_chat_model.strip() or "gpt-4o-mini"
    return "openai", model
