"""
pii_scrubber.py — Guardrail Validator 4

Scans the LLM's response text for any PII patterns (reusing the exact
regex set from Phase 3 pii_detector.py) and replaces matches with
``[REDACTED]``.  Logs a WARNING for each redaction.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

# Reuse the same compiled patterns from Phase 3
from src.query.pii_detector import _PII_PATTERNS

logger = logging.getLogger(__name__)


@dataclass
class ScrubResult:
    """Result of a PII scrub operation on response text."""
    text: str                            # cleaned response text
    was_scrubbed: bool                   # True if any PII was replaced
    redacted_types: list[str] = field(default_factory=list)  # PII types found


def scrub_pii(text: str) -> ScrubResult:
    """
    Replace all PII patterns in *text* with ``[REDACTED]``.

    Reuses the same regex patterns as
    :func:`~src.query.pii_detector.detect_pii` so the guardrail is
    consistent with the query-time filter.

    A ``WARNING`` is logged for every PII type redacted.

    Parameters
    ----------
    text:
        Raw LLM response text.

    Returns
    -------
    ScrubResult
        The cleaned text and a list of PII types that were found and
        redacted.
    """
    cleaned = text
    redacted_types: list[str] = []

    for pii_type, pattern in _PII_PATTERNS.items():
        if pattern.search(cleaned):
            redacted_types.append(pii_type)
            cleaned = pattern.sub("[REDACTED]", cleaned)
            logger.warning(
                "pii_scrubber: redacted '%s' from LLM response", pii_type
            )

    return ScrubResult(
        text=cleaned,
        was_scrubbed=bool(redacted_types),
        redacted_types=redacted_types,
    )
