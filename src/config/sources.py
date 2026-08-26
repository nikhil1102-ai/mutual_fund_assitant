"""
sources.py — Approved source allowlist.
Defines the domains and URL patterns that are permitted for retrieval.
Groww URLs are used for scheme identification ONLY, not as answer sources.
"""
import re
from typing import List

# ──────────────────────────────────────────────────────────────────────────────
# Approved source domains (answer sources)
# ──────────────────────────────────────────────────────────────────────────────

APPROVED_DOMAINS: List[str] = [
    "icicipruamc.com",
    "www.icicipruamc.com",
    "nipponindiamf.com",
    "www.nipponindiamf.com",
    "camsonline.com",
    "www.camsonline.com",
    "kfintech.com",
    "www.kfintech.com",
]

# ──────────────────────────────────────────────────────────────────────────────
# Reference-only domains (scheme identification, NOT answer sources)
# ──────────────────────────────────────────────────────────────────────────────

REFERENCE_ONLY_DOMAINS: List[str] = [
    "groww.in",
    "www.groww.in",
]

# ──────────────────────────────────────────────────────────────────────────────
# Blocked domains (never permitted for retrieval or citation)
# ──────────────────────────────────────────────────────────────────────────────

BLOCKED_DOMAINS: List[str] = [
    "reddit.com",
    "quora.com",
    "moneycontrol.com",
    "economictimes.com",
    "valueresearchonline.com",
    "morningstar.in",
    "zerodha.com",
    "paytmmoney.com",
    "etmoney.com",
]

# Pre-compiled pattern for Groww mutual-fund URLs (used in source_validator.py)
GROWW_MF_URL_PATTERN: re.Pattern = re.compile(
    r"^https://groww\.in/mutual-funds/", re.IGNORECASE
)


def is_approved_source(url: str) -> bool:
    """Return True if the URL's domain is in the approved answer-source list."""
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.lower().lstrip("www.")
    return any(domain == approved.lstrip("www.") for approved in APPROVED_DOMAINS)


def is_reference_only(url: str) -> bool:
    """Return True if the URL is a permitted reference link (Groww) but not an answer source."""
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.lower()
    return any(domain == ref for ref in REFERENCE_ONLY_DOMAINS)


def is_blocked(url: str) -> bool:
    """Return True if the URL's domain is explicitly blocked."""
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.lower()
    return any(domain == blocked or domain == f"www.{blocked}" for blocked in BLOCKED_DOMAINS)
