"""
performance_validator.py — Guardrail Validator 6

Scans the LLM's raw response for performance-comparison or return-prediction
language using the same pattern library as Phase 3 performance_detector.py.
If such language is detected, the entire response is replaced with the
standard performance-refusal text.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

# Reuse compiled patterns from Phase 3
from src.query.performance_detector import _PERFORMANCE_PATTERNS as _QUERY_PERF_PATTERNS
import re

# Additional patterns specific to LLM *response* text
_RESPONSE_PERF_PATTERNS: list[re.Pattern] = [
    # "gives / gave / has higher / better returns" (cross-fund comparison)
    re.compile(r"\b(gives|gave|has|had)\s+(higher|better|lower|more)\s+(returns?|performance|cagr)\b", re.I),
    # "(is|was) predicted to return"
    re.compile(r"\bpredicted\s+to\s+(return|perform|give)\b", re.I),
    # "consistently outperforms / underperforms"
    re.compile(r"\b(outperforms?|underperforms?)\b", re.I),
    # "generated X% CAGR compared to"
    re.compile(r"\bgenerated\b.{0,20}\bcagr\b.{0,40}\b(than|compared|vs|versus)\b", re.I),
    # "higher returns than / compared" — only cross-fund comparison form
    re.compile(r"\bhigher\s+returns?\b.{0,30}\b(than|compared)\b", re.I),
    re.compile(r"\b(than|compared)\b.{0,30}\bhigher\s+returns?\b", re.I),
]

_ALL_PERF_PATTERNS = list(_QUERY_PERF_PATTERNS) + _RESPONSE_PERF_PATTERNS

logger = logging.getLogger(__name__)

# Standard refusal message (as specified in the implementation plan)
PERFORMANCE_REFUSAL_TEXT = (
    "This assistant does not calculate, compare, rank, or predict investment "
    "returns. You may refer to the official factsheet for published performance data."
)


@dataclass
class PerformanceValidationResult:
    """Result of a performance-claim check on the LLM response."""
    text: str                           # final response text (original or refusal)
    was_replaced: bool                  # True if a performance claim was detected
    matched_pattern: Optional[str] = None


def validate_performance(response_text: str) -> PerformanceValidationResult:
    """
    Check the LLM response for return-comparison or performance-prediction
    language.

    If any performance pattern matches, the *entire* response is replaced
    with :data:`PERFORMANCE_REFUSAL_TEXT`.

    Parameters
    ----------
    response_text:
        Raw LLM completion text.

    Returns
    -------
    PerformanceValidationResult
        Contains the final text (possibly the refusal message) and flags
        indicating whether replacement occurred.
    """
    for pattern in _ALL_PERF_PATTERNS:
        m = pattern.search(response_text)
        if m:
            logger.warning(
                "performance_validator: performance claim detected — pattern='%s'",
                pattern.pattern,
            )
            return PerformanceValidationResult(
                text=PERFORMANCE_REFUSAL_TEXT,
                was_replaced=True,
                matched_pattern=pattern.pattern,
            )

    logger.debug("performance_validator: no performance claims detected")
    return PerformanceValidationResult(text=response_text, was_replaced=False)
