"""Güvenli sayfa getirici (ajan için).

Adresler arama sonuçlarından veya üçüncü taraf verisinden gelir, yani GÜVENİLMEZDİR. Bu yüzden:
- yalnızca http/https ve standart portlar; iç ağ, loopback, link-local, rezerve adresler engellenir (SSRF);
- yönlendirmeler tek tek izlenir ve her adım yeniden doğrulanır (en fazla 3);
- robots.txt'e uyulur (yasaklıysa sayfa getirilmez);
- boyut ve süre sınırı vardır; yalnızca HTML işlenir;
- içerik asla çalıştırılmaz, yalnızca metin/bağlantı çıkarılır.
Not: DNS yeniden bağlama (TOCTOU) için IP sabitleme yapılmıyor; yalnızca çözümleme sonrası kontrol var.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Callable
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from config import settings

MAX_REDIRECTS = 3
MAX_TEXT_CHARS = 60_000
ALLOWED_PORTS = {None, 80, 443}
_SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "head"}
_BLOCK_TAGS = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "footer", "header", "td"}

Resolver = Callable[[str], list[str]]


class FetchError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


@dataclass
class FetchedPage:
    url: str
    status: int
    title: str
    text: str
    links: list[tuple[str, str]] = field(default_factory=list)  # (mutlak href, bağlantı metni)
    resources: list[str] = field(default_factory=list)  # iframe/script/link kaynakları (mutlak)
    truncated: bool = False


def default_resolver(host: str) -> list[str]:
    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(host, None)})
    except socket.gaierror:
        return []


def _is_public_ip(raw: str) -> bool:
    try:
        ip = ipaddress.ip_address(raw.split("%")[0])
    except ValueError:
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or getattr(ip, "is_site_local", False)
    )


def check_public_url(url: str, resolver: Resolver = default_resolver) -> str:
    """Adres genel internete aitse temizlenmiş adresi döndürür, değilse FetchError fırlatır."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise FetchError("blocked_scheme", "Yalnızca http/https adresleri getirilir")
    host = (parsed.hostname or "").strip().lower()
    if not host or host == "localhost" or host.endswith(".localhost") or host.endswith(".local") or host.endswith(".internal"):
        raise FetchError("blocked_host", "Bu ana makine getirilemez")
    try:
        port = parsed.port
    except ValueError:
        raise FetchError("blocked_port", "Geçersiz port") from None
    if port not in ALLOWED_PORTS:
        raise FetchError("blocked_port", "Yalnızca standart portlara izin verilir")
    if parsed.username or parsed.password:
        raise FetchError("blocked_credentials", "Kimlik bilgili adresler getirilmez")
    try:
        ipaddress.ip_address(host)
        addresses = [host]
    except ValueError:
        addresses = resolver(host)
    if not addresses:
        raise FetchError("dns_failed", "Ana makine çözümlenemedi")
    if not all(_is_public_ip(a) for a in addresses):
        raise FetchError("blocked_ip", "İç ağ/özel adreslere erişim engellendi")
    return parsed._replace(fragment="").geturl()


class _PageParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base_url
        self.title = ""
        self._in_title = False
        self._skip_depth = 0
        self._chunks: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.resources: list[str] = []
        self._open_link: list[str] | None = None
        self._link_href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        if tag in ("iframe", "script", "embed") and a.get("src"):
            self.resources.append(urljoin(self.base, a["src"]))
        if tag == "link" and a.get("href") and a.get("rel", "").lower() in ("stylesheet", "preload", "alternate"):
            self.resources.append(urljoin(self.base, a["href"]))
        if tag == "a" and a.get("href"):
            self._link_href = urljoin(self.base, a["href"])
            self._open_link = []
        if tag in _SKIP_TAGS and tag != "head":
            self._skip_depth += 1
        if tag in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        if tag == "a" and self._link_href is not None:
            self.links.append((self._link_href, " ".join("".join(self._open_link or []).split())[:120]))
            self._link_href, self._open_link = None, None
        if tag in _SKIP_TAGS and tag != "head" and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
            return  # başlık metni gövdeye karışmasın
        if self._skip_depth:
            return
        self._chunks.append(data)
        if self._open_link is not None:
            self._open_link.append(data)

    @property
    def text(self) -> str:
        raw = "".join(self._chunks)
        lines = [" ".join(line.split()) for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


def parse_html(html: str, base_url: str) -> FetchedPage:
    parser = _PageParser(base_url)
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # noqa: BLE001 — bozuk HTML'de elimizdekiyle devam et
        pass
    text = parser.text
    truncated = len(text) > MAX_TEXT_CHARS
    return FetchedPage(
        url=base_url,
        status=200,
        title=" ".join(parser.title.split())[:200],
        text=text[:MAX_TEXT_CHARS],
        links=parser.links[:400],
        resources=parser.resources[:200],
        truncated=truncated,
    )


def _read_capped(response: httpx.Response, limit: int) -> tuple[bytes, bool]:
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > limit:
            chunks.append(chunk[: max(0, limit - (total - len(chunk)))])
            return b"".join(chunks), True
        chunks.append(chunk)
    return b"".join(chunks), False


def _get(client: httpx.Client, url: str, resolver: Resolver, *, max_bytes: int, accept: str) -> tuple[httpx.Response, bytes, bool, str]:
    """Yönlendirmeleri elle izleyerek (her adımı doğrulayarak) getirir. (yanıt, gövde, kesildi, son_adres)."""
    current = check_public_url(url, resolver)
    for _ in range(MAX_REDIRECTS + 1):
        with client.stream(
            "GET",
            current,
            headers={"User-Agent": settings.enrichment_user_agent, "Accept": accept},
            follow_redirects=False,
        ) as response:
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location")
                if not location:
                    raise FetchError("bad_redirect", "Yönlendirme adresi yok")
                current = check_public_url(urljoin(current, location), resolver)
                continue
            body, truncated = _read_capped(response, max_bytes)
            return response, body, truncated, current
    raise FetchError("too_many_redirects", "Çok fazla yönlendirme")


def robots_allows(url: str, client: httpx.Client, resolver: Resolver = default_resolver) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        response, body, _, _ = _get(client, robots_url, resolver, max_bytes=200_000, accept="text/plain,*/*")
    except (FetchError, httpx.HTTPError):
        return True  # robots alınamıyorsa kısıt yok sayılır
    if response.status_code != 200:
        return True
    parser = RobotFileParser()
    parser.parse(body.decode("utf-8", errors="replace").splitlines())
    ua = settings.enrichment_user_agent.split("/")[0]
    return parser.can_fetch(ua, url) and parser.can_fetch("*", url)


def fetch_page(
    url: str,
    *,
    client: httpx.Client | None = None,
    resolver: Resolver = default_resolver,
    respect_robots: bool = True,
) -> FetchedPage:
    own = client is None
    http = client or httpx.Client(timeout=settings.enrichment_fetch_timeout_sec)
    try:
        clean = check_public_url(url, resolver)
        if respect_robots and not robots_allows(clean, http, resolver):
            raise FetchError("robots_disallowed", "robots.txt bu sayfanın getirilmesine izin vermiyor")
        try:
            response, body, truncated, final_url = _get(
                http, clean, resolver, max_bytes=settings.enrichment_fetch_max_bytes, accept="text/html,application/xhtml+xml"
            )
        except httpx.TimeoutException:
            raise FetchError("timeout", "Sayfa zaman aşımına uğradı") from None
        except httpx.HTTPError:
            raise FetchError("connection", "Sayfaya bağlanılamadı") from None
        if response.status_code >= 400:
            raise FetchError("http_error", f"Sayfa {response.status_code} döndürdü")
        content_type = response.headers.get("content-type", "").lower()
        if "html" not in content_type:
            raise FetchError("not_html", "Sayfa HTML değil")
        match = re.search(r"charset=([\w-]+)", content_type)
        text = body.decode(match.group(1) if match else "utf-8", errors="replace")
        page = parse_html(text, final_url)
        page.status = response.status_code
        page.truncated = page.truncated or truncated
        return page
    finally:
        if own:
            http.close()
