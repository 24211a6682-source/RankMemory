"""Read-only 11-rule homepage checks and inert, local HTML proposals."""
import asyncio
import base64
import io
import json
import re
import zipfile
from datetime import UTC, datetime

from bs4 import BeautifulSoup, Comment

from .crawl import Blocked, CanonicalRedirect, Crawl
from .report import _sitemap, structured


def meta(soup, name, attr="name"):
    tag = soup.find("meta", attrs={attr: re.compile("^" + re.escape(name) + "$", re.I)})
    return tag.get("content", "").strip() if tag else ""


def evaluate(html, robots, sitemap):
    soup = BeautifulSoup(html, "html.parser")
    head = soup.head or soup
    title = head.title.get_text(" ", strip=True) if head.title else ""
    desc = meta(head, "description")
    images = soup.find_all("img")
    missing = sum(not image.has_attr("alt") for image in images)
    headings = [h for h in soup.find_all("h1") if h.get_text(strip=True)]
    canonical = head.find("link", rel="canonical", href=True)
    checks = [
        ("meta_description", 15, 70 <= len(desc) <= 165, f"{len(desc)} characters"),
        ("title_length", 10, 50 <= len(title) <= 60, f"{len(title)} characters"),
        ("json_ld_schema", 12, structured(soup)["has_json_ld"], "Parsed JSON-LD"),
        ("image_alt_text", 10, missing == 0, f"{missing} missing alt attributes"),
        ("sitemap_presence", 12, sitemap, "Sitemap observation"),
        ("single_h1", 10, len(headings) == 1, f"{len(headings)} nonempty H1"),
        ("og_twitter_tags", 8, bool(meta(head, "og:title", "property") and meta(head, "og:description", "property") and (meta(head, "twitter:card") or meta(head, "twitter:title"))), "Social metadata presence"),
        ("canonical_url", 7, bool(canonical and canonical.get("href", "").strip()), "Canonical tag presence"),
        ("mobile_viewport", 6, bool(meta(head, "viewport")), "Viewport presence"),
        ("html_lang", 5, bool(soup.html and soup.html.get("lang", "").strip()), "Language attribute presence"),
        ("robots_presence", 5, False if "noindex" in meta(head, "robots").lower() else robots, "Wildcard robots and meta noindex"),
    ]
    return {"score": sum(weight for _, weight, passed, _ in checks if passed),
            "checks": [dict(id=key, weight=weight, passed=passed, observed=observed)
                       for key, weight, passed, observed in checks]}


SAFE_TAGS = set("html head body title meta link main section article aside header footer nav div span p h1 h2 h3 h4 h5 h6 ul ol li dl dt dd table thead tbody tr th td img a br hr strong em b i blockquote pre code small figure figcaption".split())


def offline_copy(raw):
    # Rebuild from a small allowlist. No executable HTML, remote assets or navigation.
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup.find_all(["script", "style", "iframe", "object", "embed", "template", "noscript", "svg", "math"]):
        if tag.name is None:
            continue
        if tag.name == "script" and tag.get("type") == "application/ld+json":
            try:
                value = json.loads(tag.get_text())
                tag.attrs = {"type": "application/ld+json"}
                tag.string = json.dumps(value, ensure_ascii=True).replace("<", "\\u003c")
                continue
            except (ValueError, RecursionError):
                pass
        tag.decompose()
    for comment in soup.find_all(string=lambda value: isinstance(value, Comment)):
        comment.extract()
    for tag in list(soup.find_all(True)):
        if tag.name == "script":
            continue
        if tag.name not in SAFE_TAGS:
            tag.unwrap()
            continue
        allowed = {"html": {"lang"}, "img": {"alt"}, "meta": {"name", "property", "content"}, "link": {"rel", "href"}}.get(tag.name, set())
        if tag.name == "meta" and not (tag.get("name") or tag.get("property")):
            tag.decompose()
            continue
        if tag.name == "link" and tag.get("rel") != ["canonical"]:
            tag.decompose()
            continue
        tag.attrs = {key: value for key, value in tag.attrs.items() if key in allowed}
    if not soup.html:
        wrapper = soup.new_tag("html")
        for node in list(soup.contents):
            wrapper.append(node.extract())
        soup.append(wrapper)
    if not soup.head:
        soup.html.insert(0, soup.new_tag("head"))
    if not soup.body:
        body = soup.new_tag("body")
        for node in list(soup.html.contents):
            if node is not soup.head:
                body.append(node.extract())
        soup.html.append(body)
    csp = soup.new_tag("meta", attrs={"http-equiv": "Content-Security-Policy", "content": "default-src 'none'; base-uri 'none'; form-action 'none'"})
    soup.head.insert(0, csp)
    return soup


def fix_pack(raw, report, robots, sitemap):
    soup = offline_copy(raw)
    baseline = str(soup)
    changes = []
    head = soup.head
    title = head.title.get_text(" ", strip=True) if head.title else ""
    desc = meta(head, "description")
    if len(desc) > 165:
        # Reuse complete leading sentences only. Do not invent claims or cut words.
        candidates = [match.end() for match in re.finditer(r"[.!?](?=\s|$)", desc[:165]) if match.end() >= 70]
        if candidates:
            desc = desc[:candidates[-1]]
            head.find("meta", attrs={"name": re.compile("^description$", re.I)})["content"] = desc
            changes.append("Propose shortening the existing description at a sentence boundary.")
    elif not desc:
        for p in soup.body.find_all("p"):
            value = p.get_text(" ", strip=True)
            if len(value) >= 70:
                desc = value if len(value) <= 165 else value[:166].rsplit(" ", 1)[0]
                if 70 <= len(desc) <= 165:
                    head.append(soup.new_tag("meta", attrs={"name": "description", "content": desc}))
                    changes.append("Propose a description excerpt from visible paragraph text.")
                    break
    for attr, name, value in [("property", "og:title", title), ("property", "og:description", desc), ("name", "twitter:card", "summary")]:
        if value and not meta(head, name, attr):
            head.append(soup.new_tag("meta", attrs={attr: name, "content": value}))
            changes.append(f"Propose missing {name} metadata.")
    patched = str(soup)
    before, after = evaluate(baseline, robots, sitemap), evaluate(patched, robots, sitemap)
    if after["score"] < before["score"]:
        raise ValueError("Local score regression")
    summary = dict(report, simulation=True, before=before, after=after, changes=changes,
                   verification="Reparsed both inert HTML copies using the same 11 rules; network observations held fixed.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.before.html", baseline)
        archive.writestr("index.patched.html", patched)
        archive.writestr("CHANGES.md", "# Local simulation only\nNo website was modified.\n\n" + "\n".join("- " + change for change in changes))
        archive.writestr("rescan-report.json", json.dumps(summary, indent=2))
    if len(buf.getvalue()) > 1_400_000:
        raise ValueError("Artifact too large")
    return dict(summary, zip_base64=base64.b64encode(buf.getvalue()).decode("ascii"))


async def _scan(domain, pack):
    async with Crawl(domain) as crawl:
        robots = await crawl.robots()
        final, status, raw, _ = await crawl.fetch(crawl.root + "/")
        if status != 200 or not raw:
            raise Blocked()
        sitemap = await _sitemap(crawl, robots.get("sitemap_hint"))
        score = await asyncio.to_thread(evaluate, raw, robots["allows_indexing"], sitemap["exists"])
        report = dict(score, url=final, origin="live", fetch_engine="aiohttp+bs4", observed_at=datetime.now(UTC).isoformat(), simulation=False)
        return await asyncio.to_thread(fix_pack, raw, report, robots["allows_indexing"], sitemap["exists"]) if pack else report


async def scan(domain, pack=False):
    try:
        return await _scan(domain, pack)
    except CanonicalRedirect as redirect:
        return await _scan(redirect.domain, pack)
