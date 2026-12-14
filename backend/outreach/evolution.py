"""Evolution API (v2) istemcisi — yalnızca SalesHub'a ayrılmış örnek.

Kaynak: https://docs.evolutionfoundation.com.br (OpenAPI 2.3.7). Doğrulanamayan nokta: sendText gövdesi.
Dokümanda `textMessage.text`, çoğu v2 kurulumunda düz `text` bekleniyor. İstemci önce düz biçimi dener;
sunucu 400 ile reddederse (hiçbir şey gönderilmemiştir) iç içe biçimi dener ve hatırlar.

Güvence: anahtar hiçbir hata mesajına yazılmaz. Zaman aşımı gibi "belirsiz" hatalarda mesajın gidip gitmediği
bilinmez; çağıran bu durumda yeniden göndermez (en fazla bir kez gönderim).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import httpx

from config import settings


class EvolutionNotConfigured(RuntimeError):
    pass


class EvolutionError(RuntimeError):
    """definite=True: sunucu açıkça reddetti (mesaj gitmedi). False: sonuç belirsiz (zaman aşımı, bağlantı kopması)."""

    def __init__(self, message: str, *, definite: bool, status_code: Optional[int] = None):
        super().__init__(message)
        self.definite = definite
        self.status_code = status_code


@dataclass
class SendResult:
    message_id: Optional[str]


class EvolutionClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        instance: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: Optional[float] = None,
        http: Optional[httpx.Client] = None,
    ):
        self.base_url = (base_url if base_url is not None else settings.evolution_base_url).rstrip("/")
        self.instance = instance if instance is not None else settings.evolution_instance
        self._key = api_key if api_key is not None else settings.evolution_api_key
        if not (self.base_url and self.instance and self._key):
            raise EvolutionNotConfigured("Evolution bağlantısı .env'de tanımlı değil")
        self._http = http or httpx.Client(timeout=timeout or settings.evolution_timeout_sec)
        self._nested_text = False

    def _request(self, method: str, path: str, json: Optional[dict] = None) -> Any:
        try:
            resp = self._http.request(
                method, f"{self.base_url}{path}", json=json, headers={"apikey": self._key, "Content-Type": "application/json"}
            )
        except httpx.HTTPError as exc:
            raise EvolutionError(f"Bağlantı hatası ({type(exc).__name__})", definite=False) from None
        if resp.status_code >= 400:
            detail = resp.text[:200].replace(self._key, "***")
            raise EvolutionError(
                f"Evolution {resp.status_code}: {detail}",
                definite=resp.status_code < 500,
                status_code=resp.status_code,
            )
        try:
            return resp.json()
        except ValueError:
            return {}

    def connection_state(self) -> str:
        """open | close | connecting"""
        data = self._request("GET", f"/instance/connectionState/{self.instance}")
        return str(((data or {}).get("instance") or {}).get("state") or "unknown")

    def connect_qr(self) -> dict:
        """Eşleştirme QR'ı (base64 PNG) ve kodu; numara zaten bağlıysa boş döner."""
        data = self._request("GET", f"/instance/connect/{self.instance}") or {}
        b64 = data.get("base64") or ""
        if b64 and not b64.startswith("data:"):
            b64 = f"data:image/png;base64,{b64}"
        return {"qr": b64 or None, "pairing_code": data.get("pairingCode")}

    def phone_for_lid(self, lid_jid: str) -> str | None:
        """WhatsApp bazı konuşmaları numara yerine gizli kimlikle (LID) bildirir. Aynı konuşmadaki bizim
        giden mesajlarımızda `remoteJidAlt` gerçek numarayı taşır; onu Evolution kaydından okuruz."""
        data = self._request(
            "POST", f"/chat/findMessages/{self.instance}", json={"where": {"key": {"remoteJid": lid_jid}}, "limit": 20}
        )
        recs = data.get("messages", {}).get("records") if isinstance(data, dict) and isinstance(data.get("messages"), dict) else data
        for rec in recs if isinstance(recs, list) else []:
            key = rec.get("key") if isinstance(rec, dict) and isinstance(rec.get("key"), dict) else {}
            alt = key.get("remoteJidAlt")
            if isinstance(alt, str) and alt.endswith("@s.whatsapp.net"):
                return alt.split("@")[0]
        return None

    def logout(self) -> None:
        self._request("DELETE", f"/instance/logout/{self.instance}")

    def is_registered(self, number: str) -> bool:
        data = self._request("POST", f"/chat/whatsappNumbers/{self.instance}", {"numbers": [number]})
        rows = data if isinstance(data, list) else (data or {}).get("numbers") or []
        return any(r.get("exists") is True for r in rows if isinstance(r, dict))

    def send_text(self, number: str, text: str, delay_ms: int = 1200) -> SendResult:
        path = f"/message/sendText/{self.instance}"
        flat = {"number": number, "text": text, "delay": delay_ms}
        nested = {"number": number, "textMessage": {"text": text}, "delay": delay_ms}
        try:
            data = self._request("POST", path, nested if self._nested_text else flat)
        except EvolutionError as exc:
            if exc.status_code != 400:
                raise
            self._nested_text = not self._nested_text
            data = self._request("POST", path, nested if self._nested_text else flat)
        key = (data or {}).get("key") or {}
        return SendResult(message_id=key.get("id"))
