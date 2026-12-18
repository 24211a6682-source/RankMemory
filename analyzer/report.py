"""Bounded static HTML observations and a reproducible internal audit score."""
import asyncio
from collections import Counter
from datetime import UTC, datetime
import json
import re
from urllib.parse import urldefrag, urljoin
from uuid import uuid4

import aiohttp
from bs4 import BeautifulSoup

from services.analysis_validator import validate_analysis
from services.identity import url_domain
from .crawl import CanonicalRedirect, Crawl, target

RULES = {
    "SEO-META-MISSING-DESC": (15, "Missing meta description", "on_page"),
    "SEO-META-TITLE-ISSUE": (10, "Missing or atypical title length", "on_page"),
    "SEO-META-DUP-TITLE": (10, "Duplicate page title", "on_page"),
    "SEO-HEADING-H1-ISSUE": (8, "Review H1 count", "on_page"),
    "SEO-CONTENT-THIN": (10, "Short page text", "content"),
    "SEO-IMG-MISSING-ALT": (8, "Missing image alt attributes", "on_page"),
    "GEO-SCHEMA-MISSING-LD": (10, "No parsed JSON-LD objects", "geo_citation"),
    "TECH-ROBOTS-NOINDEX": (20, "Review intentional noindex", "technical"),
    "TECH-VIEWPORT-MISSING": (8, "Missing viewport metadata", "technical"),
    "TECH-LINK-BROKEN-404": (5, "Broken internal link", "technical"),
}


def structured(soup):
    types = set()
    parsed = 0
    for script in soup.find_all("script", type=re.compile("^application/ld\\+json$", re.I)):
        try:
            doc = json.loads(script.get_text().strip().removeprefix("<!--").removesuffix("-->"))
        except (ValueError, RecursionError):
            continue
        stack = [doc]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                stack.extend(node.values())
                value = node.get("@type", [])
                for name in value if isinstance(value, list) else [value]:
                    if isinstance(name, str):
                        types.add(name[:100])
                if "@type" in node or "@context" in node:
                    parsed += 1
    return dict(has_json_ld=bool(parsed), schema_types=sorted(types)[:40],
                evidence=f"{parsed} objects with @type or @context in parsed JSON-LD")


def extract(response, *, is_homepage=None):
    url, status, raw, ms = response
    soup = BeautifulSoup(raw, "html.parser")
    head = soup.head or soup

    def meta(name):
        tag = head.find("meta", attrs={"property" if name.startswith("og:") else "name":
                                      re.compile("^" + name + "$", re.I)})
        return (tag.get("content", "").strip()[:1000] or None) if tag else None

    title = head.title.get_text(" ", strip=True)[:1000] if head.title else None
    desc = meta("description")
    canon = head.find("link", rel="canonical")
    headings = {h: [t.get_text(" ", strip=True)[:250] for t in soup.find_all(h, limit=50)]
                for h in ("h1", "h2", "h3")}
    metadata = dict(title=title, title_length=len(title or ""), meta_description=desc,
                    meta_description_length=len(desc or ""), headings=headings,
                    language=soup.html.get("lang") if soup.html else None, meta_robots=meta("robots"),
                    canonical_url=canon.get("href") if canon else None,
                    open_graph={"og_" + k: meta("og:" + k) for k in ("title", "description", "image")})
    images = soup.find_all("img")
    links, external = [], 0
    base = soup.find("base", href=True)
    base_url = urljoin(url, base["href"]) if base else url
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith("#"):
            continue
        try:
            dest = urldefrag(urljoin(base_url, href)).url
            if url_domain(dest) != url_domain(url):
                external += 1
            else:
                links.append(str(target(dest, url_domain(url))))
        except (ValueError, UnicodeError):
            continue
    ld = structured(soup)
    viewport = bool(meta("viewport"))
    for tag in soup.find_all(["script", "style", "template", "noscript"]):
        tag.decompose()
    text = " ".join((soup.body or soup).stripped_strings).strip()
    if not text:
        raise ValueError("Empty page")
    words = re.findall(r"\b[^\W\d_]+\b", text.casefold())
    labels = sum(headings.values(), [])
    questions = [h for h in labels if h.endswith("?")]
    content = dict(word_count=len(words), content_summary=text[:200], content_excerpt=text[:500],
                   has_faq_section=any(re.search(r"\bfaq[s]?\b|frequently asked", h, re.I) for h in labels),
                   faq_questions_detected=questions, total_images=len(images),
                   images_missing_alt=sum(not t.has_attr("alt") for t in images),
                   internal_links_count=len(links), external_links_count=external, structured_data=ld)
    return (dict(url=url, status_code=status, response_time_ms=ms, html_metadata=metadata,
                 content=content,
                 is_homepage=bool(is_homepage) if is_homepage is not None else url == "https://" + url_domain(url) + "/"),
            links, words, viewport)


def score(pages, viewports, broken):
    issues, scores = [], []
    titles = Counter()
    for page, viewport in zip(pages, viewports, strict=True):
        m, c = page["html_metadata"], page["content"]
        title = " ".join((m["title"] or "").casefold().split())
        if title:
            titles[title] += 1
    for page, viewport in zip(pages, viewports, strict=True):
        m, c = page["html_metadata"], page["content"]
        title = " ".join((m["title"] or "").casefold().split())
        missing = c["images_missing_alt"]
        count = sum(b["source_page"] == page["url"] for b in broken)
        tests = [
            ("SEO-META-MISSING-DESC", not m["meta_description"], None),
            ("SEO-META-TITLE-ISSUE", not 15 <= m["title_length"] <= 65, m["title_length"]),
            ("SEO-META-DUP-TITLE", titles[title] > 1, titles[title]),
            ("SEO-HEADING-H1-ISSUE", len(m["headings"]["h1"]) != 1, len(m["headings"]["h1"])),
            ("SEO-CONTENT-THIN", c["word_count"] < 250, c["word_count"]),
            ("SEO-IMG-MISSING-ALT", missing * 5 > c["total_images"], missing),
            ("GEO-SCHEMA-MISSING-LD", not c["structured_data"]["has_json_ld"], False),
            ("TECH-ROBOTS-NOINDEX", "noindex" in (m["meta_robots"] or "").lower(), "noindex"),
            ("TECH-VIEWPORT-MISSING", not viewport, False),
            ("TECH-LINK-BROKEN-404", count > 0, count),
        ]
        applied = []
        for code, failed, value in tests:
            if failed:
                penalty, name, category = RULES[code]
                issues.append(dict(issue_id=code, affected_url=page["url"], category=category,
                                   severity="high" if penalty >= 15 else "medium", title=name,
                                   extracted_value=value, evidence=f"{name} (observed: {value})",
                                   source="static HTML and sampled HTTP responses"))
                if code != "TECH-LINK-BROKEN-404":
                    applied.append(code)
        scores.append(dict(url=page["url"], weight=2 if page["is_homepage"] else 1,
                           page_score=max(0, 100 - sum(RULES[k][0] for k in applied)),
                           applied_issue_ids=applied))
    mean = sum(s["weight"] * s["page_score"] for s in scores) / sum(s["weight"] for s in scores)
    total = max(0, int(mean + 0.5) - min(15, 5 * len({b["broken_url"] for b in broken})))
    metrics = {key: sum(p["content"][key] for p in pages)
               for key in ("total_images", "images_missing_alt", "internal_links_count", "external_links_count")}
    metrics.update(total_word_count=sum(p["content"]["word_count"] for p in pages),
                   duplicate_titles_found=sum(n - 1 for n in titles.values()))
    method = dict(methodology_version="static-1", base_score=100, page_scores=scores,
                  weighting_formula="Weighted mean (home 2, others 1), minus 5 per unique 404/410 capped at 15, floor 0, round half up",
                  deduction_rules=[dict(issue_id=k, description=v[1], penalty_points=v[0])
                                   for k, v in RULES.items()])
    return dict(seo_score=total, site_metrics=metrics, score_methodology=method, issues=issues)


def keywords(words, pages):
    counts = Counter(w for w in words if len(w) >= 4 and w not in
                     {"this", "that", "with", "from", "your", "have", "more", "about", "they", "will"})
    meta = [p["html_metadata"] for p in pages]
    return dict(content_gap_keywords=[], primary_keywords=[
        dict(keyword=w, frequency=n, current_rank=None,
             search_intent="transactional" if w in {"order", "purchase", "shop"} else "informational",
             in_title=any(w in (m["title"] or "").casefold() for m in meta),
             in_h1=any(w in " ".join(m["headings"]["h1"]).casefold() for m in meta))
        for w, n in counts.most_common(8)])


async def audit(domain, limit):
    try:
        return await _audit(domain, limit)
    except CanonicalRedirect as redirect:
        # The alternate hostname is resolved, pinned, and checked against robots independently.
        report = await _audit(redirect.domain, limit)
        report["domain"] = domain
        report["target_url"] = "https://" + domain
        report["data_sources"][0]["notes"] += f" Canonical HTTPS redirect to {redirect.domain}."
        validate_analysis(report)
        return report


async def _sitemap(crawl, hint):
    candidates = []
    if isinstance(hint, str):
        try:
            candidates.append(str(target(hint, crawl.domain)))
        except ValueError:
            pass
    default_url = crawl.root + "/sitemap.xml"
    if default_url not in candidates:
        candidates.append(default_url)
    for url in candidates:
        try:
            final, status, body, _ = await crawl.fetch(url, "sitemap")
        except (ValueError, aiohttp.ClientError, TimeoutError, KeyError):
            continue
        if status == 200:
            locs = re.findall(rb"<loc>\s*([^<\s]+)\s*</loc>", body, re.I)
            return dict(exists=True, url=final, url_count=len(locs))
        if status in (404, 410):
            return dict(exists=False, url=final, url_count=0)
    return dict(exists=None, url=None, url_count=None)


async def _audit(domain, limit):
    pages, views, words, broken = [], [], [], []
    async with Crawl(domain) as crawl:
        robots = await crawl.robots()
        sitemap_hint = robots.pop("sitemap_hint", None)
        sitemap = await _sitemap(crawl, sitemap_hint)
        root = crawl.root + "/"
        queue = {root: None}
        checked = set()
        while len(checked) < max(6, limit * 3) and crawl.remaining:
            url = next((u for u in queue if u not in checked), None)
            if not url:
                break
            checked.add(url)
            try:
                response = await crawl.fetch(url)
                final, status = response[:2]
                if status in (404, 410) and queue[url]:
                    broken.append(dict(source_page=queue[url], broken_url=url, status_code=status))
                if status == 429:
                    break
                if status != 200 or len(pages) >= limit or any(p["url"] == final for p in pages):
                    continue
                is_root = url == root
                page, links, tokens, viewport = await asyncio.to_thread(extract, response, is_homepage=is_root)
                pages.append(page)
                views.append(viewport)
                words.extend(tokens)
                for link in links[:200]:
                    queue.setdefault(link, final)
            except (ValueError, aiohttp.ClientError, TimeoutError, KeyError):
                if url == root:
                    raise
                continue
        if not pages:
            raise ValueError("No usable pages")
    def source(module, provider, notes, status="success"):
        return dict(module=module, provider=provider, origin="live", status=status, notes=notes)
    sitemap_note = (f"Sitemap found ({sitemap['url_count']} URLs)." if sitemap["exists"] is True
                    else "No sitemap at checked URL." if sitemap["exists"] is False else "Sitemap unchecked.")
    report = dict(schema_version="1.1.1", analysis_id="anl_" + uuid4().hex, domain=domain,
                  target_url=crawl.root, analyzed_at=datetime.now(UTC).isoformat(), data_mode="live",
                  crawl_summary=dict(fetch_engine="aiohttp+bs4", pages_discovered=len(queue),
                                     pages_crawled=len(pages)), pages=pages,
                  technical_seo=dict(https_enabled=True, mobile_viewport_present=views[0], robots_txt=robots,
                                     sitemap_xml=sitemap,
                                     broken_links=broken, performance=None),
                  on_page_seo=score(pages, views, broken), keyword_analysis=keywords(words, pages),
                  ai_citation_analysis=None, competitor_analysis=None, data_sources=[
                      source("crawler_and_page_extractor", "aiohttp+bs4",
                             f"Static HTML. Attempted {len(checked)} unique URLs including root. {sitemap_note}"),
                      source("on_page_and_technical_seo", "static-1", "Viewport on root. Sampled internal links only."),
                      source("keyword_analysis", "frequency", "Intent heuristic. No measured ranks or gap analysis."),
                      source("technical_performance", "none", "Not measured", "unavailable"),
                      source("ai_citation_analysis", "none", "Not measured", "unavailable")])
    validate_analysis(report)
    return report
