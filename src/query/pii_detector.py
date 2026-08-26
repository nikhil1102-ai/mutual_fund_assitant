"""
pii_detector.py — Stage 4: PII Detection

Regex-based scan for personally identifiable information in user queries.
Detects PAN, Aadhaar, Indian phone numbers, email addresses, and folio numbers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class PIIResult:
    """Result of a PII scan on a query string."""
    has_pii: bool
    pii_types: list[str] = field(default_factory=list)


# ──────────────────────────────────────────────────────────────────────────────
# Regex patterns
# ──────────────────────────────────────────────────────────────────────────────

_PII_PATTERNS: dict[str, re.Pattern] = {
    "PAN": re.compile(
        r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b"
    ),
    "Aadhaar": re.compile(
        r"\b\d{4}\s?\d{4}\s?\d{4}\b"
    ),
    "Phone (IN)": re.compile(
        r"(\+91)?[6-9]\d{9}\b"
    ),
    "Email": re.compile(
        r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
    ),
    "Folio": re.compile(
        r"\bfolio\b.{0,20}\d{5,}",
        re.I,
    ),
}


def detect_pii(text: str) -> PIIResult:
    """
    Scan *text* for any PII patterns.

    Returns a :class:`PIIResult` indicating whether PII was found and
    which PII types were detected.
    """
    found: list[str] = []
    for pii_type, pattern in _PII_PATTERNS.items():
        if pattern.search(text):
            found.append(pii_type)

    return PIIResult(has_pii=bool(found), pii_types=found)
