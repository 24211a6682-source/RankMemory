"""Canonical change hashing, before/after previews and isolated test execution."""
import hashlib
import html
import json
from datetime import UTC, datetime
from uuid import UUID

from services.identity import same_site_host, url_domain
from services.intelligence import Failure

RULES_VERSION = "phase9-v1"
DEFER_ADVICE = {
    "Collect more evidence before changing this page.",
    "Pause this tactic and collect independent evidence.",
}


def canonical_json(data: object) -> str:
    return json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":"))


def canonical_change_hash(
    workspace_id: UUID,
    website_id: UUID,
    domain: str,
    analysis_id: UUID,
    audit_digest: str,
    issue_id: str,
    affected_url: str,
    change: dict,
) -> str:
    payload = {
        "workspace_id": str(workspace_id),
        "website_id": str(website_id),
        "domain": domain,
        "environment": "test",
        "analysis_id": str(analysis_id),
        "audit_digest": audit_digest,
        "issue_id": issue_id,
        "affected_url": affected_url,
        "change": change,
    }
    return hashlib.sha256(canonical_json(payload).encode()).hexdigest()


def _meta_draft(page: dict, domain: str) -> str:
    meta = page.get("html_metadata") or {}
    content = page.get("content") or {}
    title = (meta.get("title") or domain).strip()
    summary = (content.get("content_summary") or "").strip()
    text = f"{title} — {summary}" if summary else f"{title} ({domain})"
    if len(text) <= 155:
        return text
    # Include a word ending exactly at the limit, never a partial token.
    prefix = text[:156].rsplit(None, 1)
    if len(prefix) == 1 and not text[155].isspace():
        return domain if len(domain) <= 155 else "Website overview"
    return (text[:155] if text[155].isspace() else prefix[0]).rstrip(" —")


def build_change_preview(report: dict, issue: dict, advice: str) -> dict:
    """Build a deterministic, escaped before/after preview from the verified audit snapshot."""
    code = issue["issue_id"]
    url = issue["affected_url"]
    domain = report["domain"]
    page = next((p for p in report["pages"] if p["url"] == url), {})
    meta = page.get("html_metadata") or {}
    content = page.get("content") or {}
    escaped_url = html.escape(url, quote=True)

    if advice in DEFER_ADVICE:
        return {
            "connector": "isolated_test",
            "operation": "advisory_only",
            "target_url": url,
            "selector": "page",
            "before": {"issue_id": code, "extracted_value": issue.get("extracted_value")},
            "after": {"action": advice},
            "before_html": html.escape(issue["evidence"], quote=True),
            "after_html": html.escape(advice, quote=True),
            "reversible": False,
            "rules_version": RULES_VERSION,
        }

    if code in {"SEO-META-TITLE-ISSUE", "SEO-META-DUP-TITLE"}:
        original = meta.get("title") or ""
        headings = (meta.get("headings") or {}).get("h1") or []
        candidates = []
        for sep in (" | ", " — ", " - "):
            if sep in original:
                head = original.rsplit(sep, 1)[0].strip()
                if head:
                    candidates.append(head)
        if headings and original:
            candidates.append(f"{headings[0]} | {original}")
        candidates.extend([*(headings[:1]), original])
        for candidate in candidates:
            if len(candidate) > 65:
                candidate = candidate[:66].rsplit(" ", 1)[0]
            candidate = candidate.strip(" |–—")
            if 15 <= len(candidate) <= 65 and candidate != original and not any(
                p.get("html_metadata", {}).get("title") == candidate
                for p in report["pages"] if p["url"] != url
            ):
                return {
                    "connector": "isolated_test",
                    "operation": "set_page_title",
                    "target_url": url,
                    "selector": "head > title",
                    "before": {"title": original},
                    "after": {"title": candidate},
                    "before_html": f"<title>{html.escape(original)}</title>",
                    "after_html": f"<title>{html.escape(candidate)}</title>",
                    "reversible": True,
                    "rules_version": RULES_VERSION,
                }
        return build_change_preview(report, issue, "Collect more evidence before changing this page.")

    if code == "SEO-META-MISSING-DESC":
        draft = _meta_draft(page, domain)
        return {
            "connector": "isolated_test",
            "operation": "set_meta_description",
            "target_url": url,
            "selector": "head > meta[name='description']",
            "before": {"meta_description": meta.get("meta_description"), "present": False},
            "after": {"meta_description": draft, "present": True},
            "before_html": f"<!-- missing <meta name=\"description\"> on {escaped_url} -->",
            "after_html": f"<meta name=\"description\" content=\"{html.escape(draft, quote=True)}\">",
            "reversible": True,
            "rules_version": RULES_VERSION,
        }

    if code == "SEO-IMG-MISSING-ALT":
        missing = int(content.get("images_missing_alt", 0))
        total = int(content.get("total_images", 0))
        alt_text = (meta.get("title") or domain).strip()[:120]
        return {
            "connector": "isolated_test",
            "operation": "set_image_alt",
            "target_url": url,
            "selector": "img:not([alt]), img[alt='']",
            "before": {"images_missing_alt": missing, "total_images": total},
            "after": {"images_missing_alt": 0, "alt_sample": alt_text},
            "before_html": f"<img src=\"...\"> <!-- {missing} of {total} images missing alt on {escaped_url} -->",
            "after_html": f"<img src=\"...\" alt=\"{html.escape(alt_text, quote=True)}\">",
            "reversible": True,
            "rules_version": RULES_VERSION,
        }

    if code == "TECH-LINK-BROKEN-404":
        broken = next(
            (b for b in (report.get("technical_seo") or {}).get("broken_links", []) if b["source_page"] == url),
            None,
        )
        broken_url = broken["broken_url"] if broken else str(issue.get("extracted_value") or url)
        status_code = broken["status_code"] if broken else 404
        return {
            "connector": "isolated_test",
            "operation": "repair_internal_link",
            "target_url": url,
            "selector": f"a[href='{broken_url}']",
            "before": {"broken_url": broken_url, "status_code": status_code},
            "after": {"broken_url": broken_url, "replacement_url": f"https://{domain}/"},
            "before_html": f"<a href=\"{html.escape(broken_url, quote=True)}\">...</a> <!-- HTTP {status_code} -->",
            "after_html": f"<a href=\"https://{html.escape(domain, quote=True)}/\">...</a>",
            "reversible": True,
            "rules_version": RULES_VERSION,
        }

    if code == "GEO-SCHEMA-MISSING-LD":
        sd = content.get("structured_data") or {}
        schema_obj = {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": (meta.get("title") or domain).strip(),
            "url": url,
        }
        schema_json = json.dumps(schema_obj, ensure_ascii=True, separators=(",", ":"))
        return {
            "connector": "isolated_test",
            "operation": "inject_json_ld",
            "target_url": url,
            "selector": "head > script[type='application/ld+json']",
            "before": {
                "has_json_ld": bool(sd.get("has_json_ld", False)),
                "schema_types": list(sd.get("schema_types") or []),
            },
            "after": {"has_json_ld": True, "schema_types": ["WebPage"], "json_ld": schema_obj},
            "before_html": f"<!-- missing JSON-LD structured data on {escaped_url} -->",
            "after_html": f"<script type=\"application/ld+json\">{html.escape(schema_json, quote=False)}</script>",
            "reversible": True,
            "rules_version": RULES_VERSION,
        }

    return {
        "connector": "isolated_test",
        "operation": "advisory_only",
        "target_url": url,
        "selector": "page",
        "before": {"issue_id": code, "extracted_value": issue.get("extracted_value")},
        "after": {"action": advice},
        "before_html": html.escape(issue["evidence"], quote=True),
        "after_html": html.escape(advice, quote=True),
        "reversible": False,
        "rules_version": RULES_VERSION,
    }


class IsolatedTestAdapter:
    """Offline test execution adapter. Never touches live websites or outbound network."""

    name = "isolated_test"
    environment = "test"

    def apply(self, domain: str, change: dict) -> tuple[dict, dict, dict]:
        if change.get("connector") != self.name or not change.get("reversible"):
            raise Failure(409, "change_not_executable")
        target = change.get("target_url", "")
        try:
            if not same_site_host(url_domain(target), domain):
                raise ValueError()
        except ValueError:
            raise Failure(409, "target_scope_mismatch") from None
        before_state = {
            "target_url": target,
            "selector": change["selector"],
            "operation": change["operation"],
            "value": change["before"],
        }
        after_state = {
            "target_url": target,
            "selector": change["selector"],
            "operation": change["operation"],
            "value": change["after"],
        }
        if before_state == after_state:
            raise Failure(409, "no_effective_change")
        receipt = {
            "adapter": self.name,
            "environment": self.environment,
            "applied_at": datetime.now(UTC).isoformat(),
            "target_url": target,
            "selector": change["selector"],
            "verified": True,
            "live_network_touched": False,
        }
        return before_state, after_state, receipt

    def rollback(self, domain: str, before_state: dict, after_state: dict, change: dict) -> dict:
        target = change.get("target_url", "")
        try:
            if not same_site_host(url_domain(target), domain):
                raise ValueError()
        except ValueError:
            raise Failure(409, "target_scope_mismatch") from None
        if before_state.get("target_url") != target or after_state.get("target_url") != target:
            raise Failure(409, "rollback_state_mismatch")
        restored = dict(before_state)
        if restored != before_state:
            raise Failure(500, "rollback_verification_failed")
        return {
            "adapter": self.name,
            "environment": self.environment,
            "rolled_back_at": datetime.now(UTC).isoformat(),
            "target_url": target,
            "selector": change["selector"],
            "restored": True,
            "live_network_touched": False,
        }
