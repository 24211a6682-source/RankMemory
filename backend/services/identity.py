"""Shared validation of site identities, HTTP URLs and observation times."""

import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

import idna


def canonical_domain(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected a domain name")
    host = value.strip().lower().removesuffix(".")
    try:
        host = idna.encode(host, std3_rules=True).decode("ascii")
    except idna.IDNAError as exc:
        raise ValueError("Invalid domain name") from exc
    if "." not in host or host.endswith(".") or host.split(".")[-1].isdigit():
        raise ValueError("Expected a fully qualified website domain")
    return host


_BAD_URI = re.compile(r'[\s\x00-\x1f\x7f\\<>"{}|^`]|%(?![0-9a-fA-F]{2})')


def url_domain(value: str) -> str:
    if not isinstance(value, str) or _BAD_URI.search(value):
        raise ValueError("Invalid website URL")
    parsed = urlsplit(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username is not None or parsed.netloc.endswith(":")
            or parsed.port == 0 or "[" in parsed.netloc):
        raise ValueError("Expected an HTTP(S) website URL without credentials")
    return canonical_domain(parsed.hostname)


def same_site_host(host: str, domain: str) -> bool:
    """Allow only the exact hostname and its conventional www counterpart."""
    return host == domain or host == "www." + domain or domain == "www." + host


def require_site_url(url: str, domain: str) -> None:
    if not same_site_host(url_domain(url), domain):
        raise ValueError("URL outside the website scope")


def observation_time(value: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt](?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d"
        r"(?:\.\d+)?(?:[Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d)", value
    ):
        raise ValueError("Expected an RFC 3339 timestamp with timezone")
    try:
        return datetime.fromisoformat(value.upper()).astimezone(UTC)
    except OverflowError as exc:
        raise ValueError("Timestamp out of range") from exc
