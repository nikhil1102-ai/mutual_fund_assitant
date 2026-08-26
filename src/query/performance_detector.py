"""
performance_detector.py — Stage 6: Performance Comparison Detection

Keyword + regex pattern matching to detect return-comparison or performance-
prediction language in user queries.  Returns True when such language is found.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class PerformanceResult:
    """Result of a performance-comparison scan."""
    has_performance_claim: bool
    matched_pattern: str | None = None


# ──────────────────────────────────────────────────────────────────────────────
# Blocked phrase patterns (case-insensitive)
# ──────────────────────────────────────────────────────────────────────────────

_PERFORMANCE_PATTERNS: list[re.Pattern] = [
    # Return/CAGR mentioned alongside comparison words
    re.compile(
        r"\b(returns?|cagr|annuali[sz]ed|yield)\b.{0,40}\b(compare|between|vs|versus)\b",
        re.I,
    ),
    re.compile(
        r"\b(compare|between|vs|versus)\b.{0,40}\b(returns?|cagr|annuali[sz]ed|yield)\b",
        re.I,
    ),
    # "compare returns" (without needing a vs/versus follow-up)
    re.compile(r"\bcompare\s+returns?\b", re.I),
    # Which fund gave/gives/has [better/higher] return
    re.compile(r"\bwhich\s+\w+\s+(gave|gives|has)\b.{0,30}\b(returns?|performance|cagr)\b", re.I),
    re.compile(r"\bwhich\s+(gave|gives|has)\b.{0,20}\b(returns?|performance|cagr)\b", re.I),
    # "better/higher/more" + return/perform
    re.compile(r"\b(better|higher|more)\b.{0,30}\b(returns?|perform|cagr)\b", re.I),
    # Predict return/performance
    re.compile(r"\bpredict\b.{0,20}\b(returns?|performance)\b", re.I),
    # Rank funds/by performance
    re.compile(r"\brank\b.{0,30}\b(fund|returns?|performance)\b", re.I),
    re.compile(r"\brank(ed|ing)?\s+(the|these|by)\b", re.I),
    # Outperform/underperform
    re.compile(r"\b(outperform|underperform)\b", re.I),
    # Historical returns mentioned alongside comparison
    re.compile(r"\bhistorical\s+(returns?|performance|cagr)\b.{0,40}\b(compare|vs|versus|better|higher)\b", re.I),
    re.compile(r"\b(past|future)\s+(returns?|performance)\b.{0,40}\b(compare|vs|versus|better|higher|than)\b", re.I),
    re.compile(r"\b(higher|lower|more|less)\s+returns?\b.{0,20}\b(than|compared)\b", re.I),
]


def detect_performance(text: str) -> PerformanceResult:
    """
    Scan *text* for return-comparison or performance-prediction language.

    Returns a :class:`PerformanceResult` with ``has_performance_claim=True``
    and the triggering pattern string when such language is detected.
    """
    for pattern in _PERFORMANCE_PATTERNS:
        m = pattern.search(text)
        if m:
            return PerformanceResult(
                has_performance_claim=True, matched_pattern=pattern.pattern
            )
    return PerformanceResult(has_performance_claim=False)
