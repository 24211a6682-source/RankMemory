"""No network. Exercise the crawler at its URL, DNS, HTTP and scoring boundaries."""
import asyncio
import os
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from analyzer.crawl import Blocked, CanonicalRedirect, Crawl, Pinned, public, read, target
from analyzer.report import extract, score
from services.analysis_validator import validate_analysis
from services.intelligence import Failure, HttpProducer
from tests.support import sample


def response(status=200, body=b"", **headers):
    result = MagicMock()
    result.status = status
    result.headers = headers
    result.content_type = "text/plain"
    result.content_length = None
    result.content.iter_chunked.return_value.__aiter__.return_value = [body]
    ctx = MagicMock()
    ctx.__aenter__.return_value = result
    return ctx


class CrawlerSecurity(unittest.IsolatedAsyncioTestCase):
    def test_urls_and_ip_ranges(self):
        for raw in ["http://site.org", "https://site.org:22/", "file:///etc/passwd",
                    "https://site.org@other.org", "https://site.org.evil.org",
                    "https://site.org/?session=abc", "https://site.org\\@localhost",
                    "https://[::1]", "https://127.0.0.1"]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                target(raw, "site.org")
        for address in ("::1", "10.0.0.1", "100.64.1.2", "::ffff:127.0.0.1", "169.254.169.254",
                        "224.0.0.1", "192.168.0.1", "fc00::1", "64:ff9b::a9fe:a9fe", "168.63.129.16"):
            self.assertFalse(public(address))

    async def test_pin_and_mixed_answers(self):
        answer = (socket.AF_INET, 1, 6, "", ("8.8.8.8", 443))
        with self.assertRaises(Blocked):
            Pinned("site.org", [answer, (socket.AF_INET6, 1, 6, "", ("::1", 443))])
        pinned = Pinned("site.org", [answer])
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            for _ in range(2):
                self.assertEqual((await pinned.resolve("site.org", 443))[0]["host"], "8.8.8.8")
        with self.assertRaises(Blocked):
            await pinned.resolve("elsewhere.org", 443)

    async def test_redirect_and_robots(self):
        crawl = Crawl("site.org")
        crawl.session = MagicMock()
        crawl.delay = 0
        crawl.session.get.side_effect = [
            response(200, b"User-agent: *\nDisallow: /private\n"),
            response(302, Location="/private/a"),
            response(302, Location="https://127.0.0.1/"),
            response(302, Location="//different.org/"),
        ]
        await crawl.robots()
        for _ in range(3):
            with self.assertRaises(ValueError):
                await crawl.fetch(crawl.root + "/")
        self.assertEqual(crawl.session.get.call_count, 4)
        self.assertFalse(crawl.session.get.call_args.kwargs["allow_redirects"])

    async def test_canonical_redirect_requires_exact_https_counterpart(self):
        for location in ("https://www.site.org/robots.txt", "https://www.site.org/private",
                         "https://www.site.org:8443/robots.txt", "https://www.site.org.evil.org/robots.txt"):
            crawl = Crawl("site.org")
            crawl.session = MagicMock()
            crawl.session.get.return_value = response(308, Location=location)
            with self.assertRaises(Blocked) as error:
                await crawl.robots()
            self.assertEqual(isinstance(error.exception, CanonicalRedirect),
                             location == "https://www.site.org/robots.txt")
            self.assertEqual(crawl.session.get.call_count, 1)

    async def test_fail_closed_and_limits(self):
        for status in (401, 403, 429, 500):
            crawl = Crawl("site.org")
            crawl.session = MagicMock()
            crawl.session.get.return_value = response(status)
            with self.assertRaises(Blocked):
                await crawl.robots()
        for ctx in (response(200, b"too long"), response(200, **{"Content-Encoding": "gzip"})):
            with self.assertRaises(Blocked):
                await read(ctx.__aenter__.return_value, 3)
        crawl = Crawl("site.org")
        crawl.session = MagicMock()
        crawl.session.get.side_effect = asyncio.TimeoutError
        with self.assertRaises(TimeoutError):
            await crawl.robots()

    def test_contract_and_local_switch(self):
        report = sample()
        validate_analysis(report)
        report["schema_version"] = "1.1.1"
        with self.assertRaises(ValueError):
            validate_analysis(report)
        report["crawl_summary"]["fetch_engine"] = "aiohttp+bs4"
        validate_analysis(report)
        with patch.dict(os.environ, RM_DEV_LOOPBACK="0"), self.assertRaises(Failure):
            HttpProducer("http://127.0.0.1:8001", "test")
        with patch.dict(os.environ, RM_DEV_LOOPBACK="1"):
            HttpProducer("http://127.0.0.1:8001", "test")
            with self.assertRaises(Failure):
                HttpProducer("http://example.org:8001", "test")

    def test_observations_and_bounded_link_penalty(self):
        raw = b'''<html><head><title>Example</title>
        <script type="application/ld+json">{"@graph":[{"@type":"Article"}]}</script>
        </head><body><h1>Example</h1><img alt=""><img><a href="/gone">Gone</a></body></html>'''
        page, links, words, view = extract(("https://site.org/", 200, raw, 1))
        self.assertEqual(page["content"]["structured_data"]["schema_types"], ["Article"])
        self.assertEqual(page["content"]["images_missing_alt"], 1)
        self.assertEqual(links, ["https://site.org/gone"])
        broken = [dict(source_page=page["url"], broken_url=links[0] + str(i)) for i in range(5)]
        base = score([page], [view], [])
        result = score([page], [view], broken)
        self.assertEqual(result["seo_score"], base["seo_score"] - 15)
        self.assertEqual(len(result["issues"]), len(base["issues"]) + 1)
