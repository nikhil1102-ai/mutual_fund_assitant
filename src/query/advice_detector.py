"""
advice_detector.py — Stage 5: Investment Advice Detection

Keyword + regex pattern matching to detect advisory / recommendation language
in user queries.  Returns True if advisory language is detected.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class AdviceResult:
    """Result of an advice language scan."""
    has_advice: bool
    matched_pattern: str | None = None


# ──────────────────────────────────────────────────────────────────────────────
# Blocked phrase patterns (case-insensitive)
# ──────────────────────────────────────────────────────────────────────────────

_ADVICE_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bshould\s+(i|we)\s+(invest|buy|switch|redeem|sell)\b", re.I),
    re.compile(r"\b(recommend|suggest|advise)\b.{0,40}\b(fund|scheme|invest)\b", re.I),
    re.compile(r"\b(best|top|safest|highest\s+returning)\s+(fund|scheme)\b", re.I),
    re.compile(r"\bworth\s+investing\b", re.I),
    re.compile(r"\bwhich\s+fund\s+(is|should|would)\b", re.I),
    re.compile(r"\bbetter\s+(fund|option|choice)\b", re.I),
    # Additional advisory phrases
    re.compile(r"\b(is\s+it\s+(good|bad|safe|wise|smart)\s+to\s+(invest|buy))\b", re.I),
    re.compile(r"\bshould\s+i\s+(put|park)\b.{0,20}\b(money|funds?)\b", re.I),
    re.compile(r"\b(give\s+me|provide)\s+.{0,20}\b(advice|recommendation|suggestion)\b", re.I),
]


def detect_advice(text: str) -> AdviceResult:
    """
    Scan *text* for investment-advisory language.

    Returns an :class:`AdviceResult` with ``has_advice=True`` and the
    triggering pattern string when advice language is detected.
    """
    for pattern in _ADVICE_PATTERNS:
        m = pattern.search(text)
        if m:
            return AdviceResult(has_advice=True, matched_pattern=pattern.pattern)
    return AdviceResult(has_advice=False)
