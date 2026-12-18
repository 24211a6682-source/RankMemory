"""One exact HTTPS origin per crawl. No proxy, cookies, scripts or automatic redirects."""
import asyncio
import ipaddress
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit

import aiohttp
import certifi
from protego import Protego
from yarl import URL

from services.identity import same_site_host, url_domain

BOT = "RankMemoryBot"
LIMIT = 1024 * 1024
TLS = ssl.create_default_context(cafile=certifi.where())


class Blocked(ValueError):
    pass


class CanonicalRedirect(Blocked):
    def __init__(self, domain):
        self.domain = domain
        super().__init__("Canonical HTTPS hostname redirect")


def target(raw, domain):
    u = URL(raw)
    if (len(raw) > 2048 or url_domain(raw) != domain or urlsplit(raw).netloc != domain
            or u.scheme != "https" or u.raw_host != domain or u.port != 443
            or u.query_string or u.fragment or u.user is not None):
        raise Blocked()
    return u


def public(address):
    ip = ipaddress.ip_address(address)
    if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
            or ip.is_link_local or ip.is_unspecified or ip.is_private):
        return False
    if ip.version == 6:
        return not (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip.is_site_local
                    or ip in ipaddress.ip_network("64:ff9b::/96"))
    return address != "168.63.129.16"


class Pinned(aiohttp.abc.AbstractResolver):
    def __init__(self, domain, answers):
        self.domain = domain
        if not answers or any(not public(a[4][0]) for a in answers):
            raise Blocked()
        self.answers = answers

    async def resolve(self, host, port=0, family=socket.AF_UNSPEC):
        if host != self.domain or port != 443:
            raise Blocked()
        return [dict(hostname=host, host=addr[0], port=443, family=af, proto=proto,
                     flags=socket.AI_NUMERICHOST)
                for af, _, proto, _, addr in self.answers]

    async def close(self):
        pass


async def read(response, limit):
    if (response.headers.get("Content-Encoding", "identity").lower() != "identity"
            or (response.content_length or 0) > limit):
        raise Blocked()
    data = bytearray()
    async for chunk in response.content.iter_chunked(32768):
        data.extend(chunk)
        if len(data) > limit:
            raise Blocked()
    return bytes(data)


class Crawl:
    def __init__(self, domain):
        self.domain = domain
        self.root = "https://" + domain
        self.rules = None
        self.delay = 0.35
        self.next_request = 0
        self.remaining = 18

    async def __aenter__(self):
        target(self.root, self.domain)
        answers = await asyncio.get_running_loop().getaddrinfo(
            self.domain, 443, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM)
        connector = aiohttp.TCPConnector(resolver=Pinned(self.domain, answers), limit=1, ssl=TLS)
        self.session = aiohttp.ClientSession(
            connector=connector, cookie_jar=aiohttp.DummyCookieJar(), trust_env=False,
            headers={"User-Agent": BOT + "/1.0", "Accept-Encoding": "identity"},
            auto_decompress=False, timeout=aiohttp.ClientTimeout(total=6, connect=3))
        return self

    async def __aexit__(self, *args):
        await self.session.close()

    async def fetch(self, url, kind="page"):
        accept = {
            "robots": "text/plain,*/*;q=0.5",
            "sitemap": "application/xml,text/xml,*/*;q=0.5",
        }.get(kind, "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8")
        for _ in range(4):
            dest = target(url, self.domain)
            if kind != "robots" and (self.rules is None or not self.rules.can_fetch(str(dest), BOT)):
                raise Blocked()
            if self.remaining <= 0:
                raise Blocked()
            self.remaining -= 1
            await asyncio.sleep(max(0, self.next_request - time.monotonic()))
            start = time.monotonic()
            self.next_request = start + self.delay
            async with self.session.get(dest, headers={"Accept": accept}, allow_redirects=False) as r:
                if r.status in (301, 302, 303, 307, 308):
                    redirected = urljoin(str(dest), r.headers["Location"])
                    host = url_domain(redirected)
                    if (host != self.domain and same_site_host(host, self.domain)
                            and str(dest) in (self.root + "/", self.root + "/robots.txt")):
                        target(redirected, host)
                        if (urlsplit(redirected).path or "/") == (dest.path or "/"):
                            raise CanonicalRedirect(host)
                    url = redirected
                    continue
                body = b""
                if r.status == 200:
                    if kind == "page" and r.content_type not in ("text/html", "application/xhtml+xml"):
                        raise Blocked()
                    if kind == "robots" and r.content_type != "text/plain":
                        raise Blocked()
                    if kind == "sitemap" and r.content_type not in ("application/xml", "text/xml", "text/plain"):
                        raise Blocked()
                    body = await read(r, 512000 if kind in ("robots", "sitemap") else LIMIT)
                return str(dest), r.status, body, round(1000 * (time.monotonic() - start))
        raise Blocked()

    async def robots(self):
        _, status, body, _ = await self.fetch(self.root + "/robots.txt", "robots")
        if status not in (200, 404, 410):
            raise Blocked()
        text = body.decode("utf-8-sig")
        self.rules = Protego.parse(text)
        self.delay = max(self.delay, self.rules.crawl_delay(BOT) or 0)
        if not self.rules.can_fetch(self.root + "/", BOT):
            raise Blocked()
        sitemaps = list(self.rules.sitemaps) if hasattr(self.rules, "sitemaps") else []
        return dict(exists=status == 200, allows_indexing=self.rules.can_fetch(self.root + "/", "*"),
                    evidence=f"robots.txt HTTP {status}, wildcard rule for /",
                    sitemap_hint=sitemaps[0] if sitemaps else None)
