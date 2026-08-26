"""
advice_validator.py — Guardrail Validator 5

Scans the LLM's raw response for investment-advisory language using the
same pattern library as Phase 3 advice_detector.py.  If advisory language
is detected, the entire response is replaced with the standard refusal text.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

# Reuse compiled patterns from Phase 3
from src.query.advice_detector import _ADVICE_PATTERNS as _QUERY_ADVICE_PATTERNS
import re

# Additional patterns specific to LLM *response* text (slightly different
# phrasing from user-query advisory language)
_RESPONSE_ADVICE_PATTERNS: list[re.Pattern] = [
    # "You should invest / buy / sell / switch"
    re.compile(r"\byou\s+should\s+(invest|buy|sell|switch|redeem)\b", re.I),
    # "I recommend / suggest / advise"
    re.compile(r"\b(I|we)\s+(recommend|suggest|advise)\b", re.I),
    # "is a good / great / excellent investment"
    re.compile(r"\bis\s+a\s+(good|great|excellent|ideal|suitable)\s+investment\b", re.I),
    # "consider investing"
    re.compile(r"\bconsider\s+investing\b", re.I),
    # "ideal for investors who ..."
    re.compile(r"\bideal\s+for\s+investors\b", re.I),
]

_ALL_ADVICE_PATTERNS = list(_QUERY_ADVICE_PATTERNS) + _RESPONSE_ADVICE_PATTERNS

logger = logging.getLogger(__name__)

# Standard refusal message (as specified in the implementation plan)
ADVICE_REFUSAL_TEXT = (
    "This assistant provides factual information only and cannot offer "
    "investment advice, recommendations, or opinions."
)


@dataclass
class AdviceValidationResult:
    """Result of an advice-language check on the LLM response."""
    text: str                           # final response text (original or refusal)
    was_replaced: bool                  # True if advisory language was detected
    matched_pattern: Optional[str] = None


def validate_advice(response_text: str) -> AdviceValidationResult:
    """
    Check the LLM response for investment-advisory language.

    If any advisory pattern matches, the *entire* response is replaced
    with :data:`ADVICE_REFUSAL_TEXT`.

    Parameters
    ----------
    response_text:
        Raw LLM completion text.

    Returns
    -------
    AdviceValidationResult
        Contains the final text (possibly the refusal message) and flags
        indicating whether replacement occurred.
    """
    for pattern in _ALL_ADVICE_PATTERNS:
        m = pattern.search(response_text)
        if m:
            logger.warning(
                "advice_validator: advisory language detected — pattern='%s'",
                pattern.pattern,
            )
            return AdviceValidationResult(
                text=ADVICE_REFUSAL_TEXT,
                was_replaced=True,
                matched_pattern=pattern.pattern,
            )

    logger.debug("advice_validator: no advisory language detected")
    return AdviceValidationResult(text=response_text, was_replaced=False)
