"""Read-only boundary for both WebsiteIntelligenceReport contracts."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from services.identity import canonical_domain, observation_time, require_site_url, url_domain

_SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "analysis_schema.json"
_schema = json.loads(_SCHEMA.read_text(encoding="utf-8"))
Draft202012Validator.check_schema(_schema)
_formats = FormatChecker()


@_formats.checks("uri", raises=ValueError)
def _website_uri(value: object) -> bool:
    return not isinstance(value, str) or bool(url_domain(value))


@_formats.checks("date-time", raises=ValueError)
def _timestamp(value: object) -> bool:
    return not isinstance(value, str) or bool(observation_time(value))


_validator = Draft202012Validator(_schema, format_checker=_formats)
_new = json.loads(_SCHEMA.with_name("analysis_schema_v1_1_1.json").read_text(encoding="utf8"))
Draft202012Validator.check_schema(_new)
_aiohttp_validator = Draft202012Validator(_new, format_checker=_formats)


@dataclass(frozen=True)
class AnalysisCheck:
    domain: str
    warnings: tuple[str, ...]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _citation(citation: dict[str, Any] | None) -> None:
    if citation is None:
        return
    n = citation["queries_tested_count"]
    results = citation["query_results"]
    rate = citation["citation_rate"]
    cited = citation["domain_cited_count"]
    mentioned = citation["brand_mentioned_count"]
    for count in (n, cited, mentioned):
        _require(count is None or count >= 0, "Negative citation count")
    if citation["status"] == "unavailable":
        _require(rate is None and not results and not cited and not mentioned,
                 "Unavailable citation data cannot report results")
        return
    _require(bool((citation["engine_used"] or "").strip()), "Missing citation engine")
    _require(n is not None, "Missing query count")
    for count in (cited, mentioned):
        _require(count is None or count <= n, "Citation count exceeds query count")
    if rate is not None:
        _require(bool(n) and cited is not None and abs(rate - cited / n) <= 0.005,
                 "Citation rate disagrees with counts")
    if results is not None:
        _require(len(results) == n, "Citation query count mismatch")
        for key, count in (("domain_cited", cited), ("brand_mentioned", mentioned)):
            _require(count is None or sum(row[key] for row in results) == count,
                     "Citation results disagree with counts")
        for row in results:
            _require(bool(row["source"].strip()), "Missing citation source")
            for url in row["cited_urls"]:
                url_domain(url)


def validate_analysis(report: dict[str, Any]) -> AnalysisCheck:
    try:
        json.dumps(report, allow_nan=False)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError("Expected finite JSON data") from exc
    validator = (_aiohttp_validator if isinstance(report, dict) and report.get("schema_version") == "1.1.1"
                 else _validator)
    error = next(validator.iter_errors(report), None)
    if error:
        raise ValueError(f"Contract violation at {error.json_path} ({error.validator})")
    domain = canonical_domain(report["domain"])
    require_site_url(report["target_url"], domain)
    _require(len(report["analysis_id"].strip()) >= 8, "Invalid analysis ID")
    _require("|" not in report["analysis_id"], "Ambiguous analysis document key")
    sources = report["data_sources"]
    expected = {"live": {"live"}, "synthetic": {"synthetic"}, "hybrid": {"live", "synthetic"}}
    _require({s["origin"] for s in sources} == expected[report["data_mode"]],
             "Source origins conflict with analysis mode")
    _require(any(s["status"] != "unavailable" for s in sources), "No usable source")
    for source in sources:
        _require(all(source[k].strip() for k in ("module", "provider")), "Missing provenance")

    pages = report["pages"]
    urls = {page["url"] for page in pages}
    crawl = report["crawl_summary"]
    _require(len(urls) == len(pages) <= crawl["pages_crawled"] <= crawl["pages_discovered"],
             "Duplicate pages or inconsistent crawl counts")
    warnings: list[str] = []
    for index, page in enumerate(pages):
        require_site_url(page["url"], domain)
        _require(100 <= page["status_code"] <= 599 and page["response_time_ms"] >= 0,
                 "Invalid page response")
        content = page["content"]
        _require(content["images_missing_alt"] <= content["total_images"], "Invalid image counts")
        meta = page["html_metadata"]
        for key in ("title", "meta_description"):
            length = meta[key + "_length"]
            _require(length >= 0, "Negative metadata length")
            if length != len(meta[key] or ""):
                warnings.append(f"pages[{index}].{key}_length differs from text length")
    tech = report["technical_seo"]
    for link in tech["broken_links"]:
        _require(link["source_page"] in urls, "Unknown broken-link source page")
        url_domain(link["broken_url"])
    for key in ("lcp_ms", "inp_ms", "cls_score"):
        _require(((tech["performance"] or {}).get(key) or 0) >= 0, "Negative performance value")
    _require((tech["sitemap_xml"]["url_count"] or 0) >= 0, "Negative sitemap size")

    seo = report["on_page_seo"]
    metrics = seo["site_metrics"]
    for key in ("total_word_count", "total_images", "images_missing_alt",
                "internal_links_count", "external_links_count", "duplicate_titles_found"):
        _require(metrics[key] >= 0, "Negative site count")
    _require(metrics["images_missing_alt"] <= metrics["total_images"], "Invalid site image counts")
    seen = set()
    for issue in seo["issues"]:
        _require(issue["affected_url"] in urls, "Issue outside analyzed pages")
        _require("|" not in issue["issue_id"], "Ambiguous issue document key")
        _require(all(issue[k].strip() for k in ("issue_id", "evidence", "source", "title")),
                 "Missing issue evidence or identity")
        key = (issue["issue_id"], issue["affected_url"])
        _require(key not in seen, "Duplicate issue document identity")
        seen.add(key)

    method = seo["score_methodology"]
    scores = method["page_scores"]
    for row in scores:
        _require(row["url"] in urls and row["weight"] > 0 and 0 <= row["page_score"] <= 100,
                 "Invalid page score or scope")
    formula = ("weighted_average(page_scores) where homepage weight = 2.0 and "
               "subpage weight = 1.0, minus 5 points per site-wide broken link")
    if scores and method["weighting_formula"] == formula:
        weighted = sum(r["weight"] * r["page_score"] for r in scores) / sum(r["weight"] for r in scores)
        if abs(max(0, weighted - 5 * len(tech["broken_links"])) - seo["seo_score"]) > 0.5:
            warnings.append("Reported SEO score differs from the declared formula")
    for keyword in report["keyword_analysis"]["primary_keywords"]:
        rank = keyword["current_rank"]
        _require(keyword["frequency"] >= 0 and (rank is None or rank >= 1), "Invalid keyword metric")
    for competitor in report.get("competitor_analysis") or []:
        url_domain(competitor["competitor_url"])
        for key, upper in (("seo_score", 100), ("citation_rate", 1)):
            _require(competitor[key] is None or 0 <= competitor[key] <= upper, "Invalid competitor metric")
    _citation(report["ai_citation_analysis"])
    return AnalysisCheck(domain, tuple(warnings))
