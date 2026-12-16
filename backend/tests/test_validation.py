import hashlib
import unittest
from pathlib import Path

from pydantic import ValidationError

from services.analysis_validator import validate_analysis
from services.identity import canonical_domain, url_domain
from tests.support import outcome, sample


class AnalysisTests(unittest.TestCase):
    def test_shared_bytes(self):
        for name, digest in {
            "schemas/analysis_schema.json": "6ba64f11f8867948461ea2add27e9e00ab736f56bb9b3718a9515146d2cf979a",
            "fixtures/sample_analysis.json": "df2c1345c4739adfe42b2851f83f227df08ff0cd2750a3596c7bb6cb638f835b",
        }.items():
            path = Path(__file__).resolve().parents[1] / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)

    def test_sample_is_unchanged_with_two_warnings(self):
        report = sample()
        check = validate_analysis(report)
        self.assertEqual(check.domain, "acmecloud.io")
        self.assertEqual(len(check.warnings), 2)
        self.assertEqual(report, sample())

    def test_canonical_identity(self):
        self.assertEqual(canonical_domain(" AcmeCloud.IO. "), "acmecloud.io")
        self.assertEqual(canonical_domain("bücher.example"), "xn--bcher-kva.example")
        for domain in ("", "localhost", "a..com", "*.com", "127.0.0.1", "a.com:80", "a.com/"):
            with self.subTest(domain=domain), self.assertRaises(ValueError):
                canonical_domain(domain)

    def test_bad_urls(self):
        for url in ("example.com", "file:///tmp", "https://a.com:65536", "https://a.com/%xx",
                    "https://user@a.com", "https://a.com/ a", "https://a.com/\n", "http://a.com:"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                url_domain(url)

    def test_structural_and_semantic_failures(self):
        for path, value in [
            ("schema_version", "2"), ("pages", []), ("analyzed_at", "bad date"),
            ("analysis_id", "analysis|key"), ("on_page_seo.issues.0.issue_id", "ambiguous|key"),
            ("analyzed_at", "2026-02-30T00:00:00Z"), ("analyzed_at", "2026-01-01T00:00:00"),
            ("analyzed_at", "2026-01-01T00:00:00+05:61"), ("target_url", "bad url"),
            ("target_url", "https://other.org"), ("domain", ""), ("analysis_id", " " * 8),
            ("pages.0.url", "https://other.org/"), ("pages.0.status_code", 900),
            ("pages.0.response_time_ms", -1), ("pages.0.content.images_missing_alt", 7),
            ("pages.0.html_metadata.title_length", -1), ("crawl_summary.pages_crawled", 20),
            ("on_page_seo.issues.0.affected_url", "https://acmecloud.io/unseen"),
            ("on_page_seo.issues.0.evidence", " "), ("on_page_seo.site_metrics.images_missing_alt", 12),
            ("on_page_seo.score_methodology.page_scores.0.weight", 0),
            ("technical_seo.broken_links.0.source_page", "https://other.org"),
            ("technical_seo.performance", {"lcp_ms": -1}), ("technical_seo.sitemap_xml.url_count", -1),
            ("data_mode", "live"), ("data_mode", "synthetic"), ("data_sources", []),
            ("data_sources.0.provider", " "), ("keyword_analysis.primary_keywords.0.current_rank", 0),
            ("ai_citation_analysis.citation_rate", float("nan")), ("ai_citation_analysis.citation_rate", 0),
            ("ai_citation_analysis.brand_mentioned_count", 3), ("ai_citation_analysis.status", "unavailable"),
            ("ai_citation_analysis.query_results.0.source", ""), ("ai_citation_analysis.query_results", []),
            ("ai_citation_analysis.domain_cited_count", -1), ("ai_citation_analysis.engine_used", ""),
        ]:
            report = sample()
            *keys, last = path.split(".")
            node = report
            for key in keys:
                node = node[int(key) if key.isnumeric() else key]
            node[last] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate_analysis(report)

    def test_duplicate_identity(self):
        report = sample()
        issues = report["on_page_seo"]["issues"]
        issues.append(issues[0])
        with self.assertRaises(ValueError):
            validate_analysis(report)

    def test_absent_citations_remain_unknown(self):
        validate_analysis(sample() | {"ai_citation_analysis": None})


class OutcomeTests(unittest.TestCase):
    def test_historical_fixtures(self):
        self.assertEqual([outcome(i).outcome for i in range(3)], ["positive", "negative", "neutral"])

    def test_no_self_certification(self):
        for mode in ("synthetic", "live"):
            for key in ("measurement_verified", "causality_verified"):
                with self.subTest(mode=mode, key=key), self.assertRaises(ValidationError):
                    outcome(data_mode=mode, **{key: True})

    def test_timestamps(self):
        self.assertEqual(outcome(implemented_at="2026-08-01T05:30:00+05:30").implemented_at.hour, 0)
        for value in ("2026-08-02T00:00:00", "2025-01-01T00:00:00Z", 1):
            with self.assertRaises(ValidationError):
                outcome(evaluated_at=value)

    def test_evidence_identity_and_metrics(self):
        for field in ("experiment_id", "issue_id", "domain", "evidence", "source", "strategy"):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                outcome(**{field: " "})
        for change in ({"affected_url": "https://other.org"}, {"metrics_before": {}},
                       {"metrics_after": {"seo_score": 1}}, {"outcome": "negative"},
                       {"outcome": "neutral"}, {"measurement_verified": "false"},
                       {"metrics_after": {"organic_clicks": True}}, {"extra_metric": 5},
                       {"metrics_after": {"average_search_position": float("inf")}}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                outcome(**change)

    def test_inconclusive_and_mixed(self):
        outcome(metrics_before={}, metrics_after={}, outcome="inconclusive")
        with self.assertRaises(ValidationError):
            outcome(metrics_before={"organic_clicks": 2, "seo_score": 2},
                    metrics_after={"organic_clicks": 1, "seo_score": 3})
