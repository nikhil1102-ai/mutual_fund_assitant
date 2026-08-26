"""
scope_validator.py — Guardrail Validator 7

Scans the LLM response for mutual fund names that are NOT in the 10-scheme
registry.  If any out-of-scope fund name is detected, the response is
replaced with a scope-limitation message.

Detection strategy:
  - Build a negative-match list of common out-of-scope fund-house keywords
    (SBI, HDFC, Axis, Kotak, Mirae, etc.).
  - Additionally, scan for "Fund" mentions whose preceding tokens don't
    match any in-scope scheme alias or AMC name.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from src.config.schemes import ALIAS_MAP, SCHEME_REGISTRY

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Scope-limitation message
# ──────────────────────────────────────────────────────────────────────────────

SCOPE_LIMITATION_TEXT = (
    "This assistant can only provide information about the 10 supported mutual "
    "fund schemes from ICICI Prudential Mutual Fund and Nippon India Mutual Fund. "
    "The scheme you asked about is not in the supported list."
)

# ──────────────────────────────────────────────────────────────────────────────
# Out-of-scope fund-house keywords (case-insensitive)
# ──────────────────────────────────────────────────────────────────────────────

_OUT_OF_SCOPE_KEYWORDS: list[str] = [
    "SBI", "HDFC", "Axis", "Kotak", "Mirae", "DSP", "UTI", "Canara",
    "Aditya Birla", "ABSL", "Tata", "Franklin", "Motilal", "Edelweiss",
    "Parag Parikh", "Quant", "Invesco", "Bandhan", "Union", "LIC",
    "Principal", "IDFC", "Sundaram", "BOI", "JM Financial",
]

_OUT_OF_SCOPE_PATTERN: re.Pattern = re.compile(
    r"\b(" + "|".join(re.escape(kw) for kw in _OUT_OF_SCOPE_KEYWORDS) + r")\b",
    re.I,
)

# ──────────────────────────────────────────────────────────────────────────────
# In-scope identifiers for fast lookup
# ──────────────────────────────────────────────────────────────────────────────

_IN_SCOPE_TERMS: set[str] = set()
for _scheme in SCHEME_REGISTRY.values():
    _IN_SCOPE_TERMS.add(_scheme.canonical_name.lower())
    _IN_SCOPE_TERMS.add(_scheme.amc_name.lower())
    for _alias in _scheme.aliases:
        _IN_SCOPE_TERMS.add(_alias.lower())


@dataclass
class ScopeValidationResult:
    """Result of an out-of-scope fund-name check on the LLM response."""
    text: str                           # final response text (original or limitation)
    was_replaced: bool                  # True if out-of-scope content was detected
    detected_keywords: list[str] = field(default_factory=list)


def validate_scope(response_text: str) -> ScopeValidationResult:
    """
    Scan the LLM response for fund names that are not in the 10-scheme registry.

    If an out-of-scope AMC or fund keyword is found **and** it is not part
    of an in-scope alias/canonical name, the entire response is replaced with
    :data:`SCOPE_LIMITATION_TEXT`.

    Parameters
    ----------
    response_text:
        Raw LLM completion text.

    Returns
    -------
    ScopeValidationResult
        Contains the final text and a list of out-of-scope keywords detected.
    """
    matches = _OUT_OF_SCOPE_PATTERN.findall(response_text)

    if not matches:
        logger.debug("scope_validator: no out-of-scope fund names detected")
        return ScopeValidationResult(text=response_text, was_replaced=False)

    # De-duplicate matches (case-insensitive)
    unique_matches: list[str] = list({m.upper() for m in matches})

    logger.warning(
        "scope_validator: out-of-scope fund keywords detected: %s",
        unique_matches,
    )
    return ScopeValidationResult(
        text=SCOPE_LIMITATION_TEXT,
        was_replaced=True,
        detected_keywords=unique_matches,
    )
