"""Güvenli sayfa getirici: SSRF engelleri, yönlendirme, robots.txt, boyut sınırı, HTML ayrıştırma (ağ yok)."""

from __future__ import annotations

import httpx
import pytest

from agent import web_fetch as wf
from config import settings

PUBLIC = "93.184.216.34"


def resolver_for(mapping: dict[str, list[str]]):
    return lambda host: mapping.get(host, [])


def public_resolver(host: str) -> list[str]:
    return [PUBLIC]


def client_for(routes: dict[str, httpx.Response | Exception]):
    """URL -> yanıt eşlemesi; eşleşmeyen adres 404 döner. Çağrı sırasını kaydeder."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        seen.append(url)
        item = routes.get(url)
        if isinstance(item, Exception):
            raise item
        return item if item is not None else httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def html_response(body: str, status: int = 200, **headers) -> httpx.Response:
    return httpx.Response(status, content=body.encode("utf-8"), headers={"content-type": "text/html; charset=utf-8", **headers})


# --- SSRF ---


@pytest.mark.parametrize(
    "url, code",
    [
        ("file:///etc/passwd", "blocked_scheme"),
        ("ftp://example.com/x", "blocked_scheme"),
        ("javascript:alert(1)", "blocked_scheme"),
        ("http://localhost/admin", "blocked_host"),
        ("http://foo.localhost/", "blocked_host"),
        ("http://router.local/", "blocked_host"),
        ("http://127.0.0.1/", "blocked_ip"),
        ("http://10.0.0.5/", "blocked_ip"),
        ("http://192.168.1.1/", "blocked_ip"),
        ("http://172.16.0.1/", "blocked_ip"),
        ("http://169.254.169.254/latest/meta-data/", "blocked_ip"),
        ("http://[::1]/", "blocked_ip"),
        ("http://0.0.0.0/", "blocked_ip"),
        ("http://example.com:8080/", "blocked_port"),
        ("http://user:pass@example.com/", "blocked_credentials"),
    ],
)
def test_blocks_unsafe_urls(url, code):
    with pytest.raises(wf.FetchError) as info:
        wf.check_public_url(url, public_resolver)
    assert info.value.code == code


def test_hostname_resolving_to_private_ip_is_blocked():
    resolver = resolver_for({"evil.example": ["10.1.2.3"]})
    with pytest.raises(wf.FetchError) as info:
        wf.check_public_url("https://evil.example/", resolver)
    assert info.value.code == "blocked_ip"


def test_mixed_public_and_private_resolution_is_blocked():
    resolver = resolver_for({"mixed.example": [PUBLIC, "127.0.0.1"]})
    with pytest.raises(wf.FetchError):
        wf.check_public_url("https://mixed.example/", resolver)


def test_unresolvable_host_fails_cleanly():
    with pytest.raises(wf.FetchError) as info:
        wf.check_public_url("https://nope.example/", resolver_for({}))
    assert info.value.code == "dns_failed"


def test_public_url_passes_and_fragment_is_dropped():
    assert wf.check_public_url("https://example.com/a#frag", public_resolver) == "https://example.com/a"


# --- getirme ---


def test_fetch_parses_text_links_and_resources():
    page_html = (
        "<html><head><title> Ali  Berber </title><script src='https://widget.booksy.com/w.js'></script></head>"
        "<body><h1>Ali Berber</h1><p>Randevu: <a href='/randevu'>online randevu al</a> "
        "<a href='https://www.instagram.com/aliberber/'>Instagram</a></p><script>var secret=1;</script>"
        "<iframe src='https://booksy.com/embed/1'></iframe></body></html>"
    )
    client, _ = client_for({"https://aliberber.com/": html_response(page_html)})
    page = wf.fetch_page("https://aliberber.com/", client=client, resolver=public_resolver, respect_robots=False)

    assert page.title == "Ali Berber" and page.status == 200
    assert "online randevu al" in page.text and "secret" not in page.text
    assert page.text.count("Ali Berber") == 1  # başlık gövdeye karışmaz
    assert ("https://aliberber.com/randevu", "online randevu al") in page.links
    assert ("https://www.instagram.com/aliberber/", "Instagram") in page.links
    assert "https://widget.booksy.com/w.js" in page.resources and "https://booksy.com/embed/1" in page.resources


def test_redirect_to_private_address_is_blocked():
    client, seen = client_for(
        {"https://short.example/": httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})}
    )
    with pytest.raises(wf.FetchError) as info:
        wf.fetch_page("https://short.example/", client=client, resolver=public_resolver, respect_robots=False)
    assert info.value.code == "blocked_ip"
    assert all("169.254" not in u for u in seen)  # iç adrese hiç istek atılmadı


def test_redirect_chain_is_followed_and_limited():
    ok = html_response("<html><body>Merhaba</body></html>")
    client, _ = client_for(
        {
            "https://a.example/": httpx.Response(301, headers={"location": "https://b.example/"}),
            "https://b.example/": ok,
        }
    )
    page = wf.fetch_page("https://a.example/", client=client, resolver=public_resolver, respect_robots=False)
    assert page.url == "https://b.example/" and "Merhaba" in page.text

    loop = {f"https://l{i}.example/": httpx.Response(302, headers={"location": f"https://l{i+1}.example/"}) for i in range(10)}
    client, _ = client_for(loop)
    with pytest.raises(wf.FetchError) as info:
        wf.fetch_page("https://l0.example/", client=client, resolver=public_resolver, respect_robots=False)
    assert info.value.code == "too_many_redirects"


def test_non_html_and_http_errors_are_rejected():
    client, _ = client_for(
        {
            "https://x.example/file.pdf": httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"}),
            "https://x.example/gone": httpx.Response(404),
        }
    )
    with pytest.raises(wf.FetchError) as a:
        wf.fetch_page("https://x.example/file.pdf", client=client, resolver=public_resolver, respect_robots=False)
    with pytest.raises(wf.FetchError) as b:
        wf.fetch_page("https://x.example/gone", client=client, resolver=public_resolver, respect_robots=False)
    assert a.value.code == "not_html" and b.value.code == "http_error"


def test_body_is_capped(monkeypatch):
    monkeypatch.setattr(settings, "enrichment_fetch_max_bytes", 1000)
    big = "<html><body>" + ("a" * 5000) + "</body></html>"
    client, _ = client_for({"https://big.example/": html_response(big)})
    page = wf.fetch_page("https://big.example/", client=client, resolver=public_resolver, respect_robots=False)
    assert page.truncated and len(page.text) <= 1000


def test_timeout_is_reported_cleanly():
    client, _ = client_for({"https://slow.example/": httpx.ReadTimeout("t")})
    with pytest.raises(wf.FetchError) as info:
        wf.fetch_page("https://slow.example/", client=client, resolver=public_resolver, respect_robots=False)
    assert info.value.code == "timeout"


# --- robots.txt ---


def test_robots_disallow_blocks_fetch_and_page_is_never_requested():
    client, seen = client_for(
        {
            "https://shop.example/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /", headers={"content-type": "text/plain"}),
            "https://shop.example/": html_response("<html><body>gizli</body></html>"),
        }
    )
    with pytest.raises(wf.FetchError) as info:
        wf.fetch_page("https://shop.example/", client=client, resolver=public_resolver)
    assert info.value.code == "robots_disallowed"
    assert "https://shop.example/" not in seen


def test_missing_robots_means_allowed():
    client, seen = client_for({"https://open.example/": html_response("<html><body>Selam</body></html>")})
    page = wf.fetch_page("https://open.example/", client=client, resolver=public_resolver)
    assert "Selam" in page.text and "https://open.example/robots.txt" in seen


def test_robots_allow_for_specific_path_only():
    robots = "User-agent: *\nDisallow: /admin\n"
    client, _ = client_for(
        {
            "https://site.example/robots.txt": httpx.Response(200, text=robots, headers={"content-type": "text/plain"}),
            "https://site.example/iletisim": html_response("<html><body>İletişim</body></html>"),
        }
    )
    assert wf.fetch_page("https://site.example/iletisim", client=client, resolver=public_resolver).text == "İletişim"
