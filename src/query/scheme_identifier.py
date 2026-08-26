"""
scheme_identifier.py — Stage 2: Scheme Identification

Resolves free-text query into a structured SchemeMatch using a 4-level
matching hierarchy (exact → alias → AMC-level → fuzzy).
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Optional

from src.config.schemes import ALIAS_MAP, SCHEME_REGISTRY, SchemeDefinition

# ──────────────────────────────────────────────────────────────────────────────
# Return type
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class SchemeMatch:
    """A resolved scheme reference extracted from a user query."""
    scheme_name: str
    amc_name: str
    scheme_identifier: str
    confidence: float  # 0.0 – 1.0


# ──────────────────────────────────────────────────────────────────────────────
# AMC-level trigger phrases (level 3 matching)
# ──────────────────────────────────────────────────────────────────────────────

_AMC_TOKENS: dict[str, str] = {
    "icici prudential": "ICICI Prudential Mutual Fund",
    "icici pru": "ICICI Prudential Mutual Fund",
    "nippon india": "Nippon India Mutual Fund",
    "nippon": "Nippon India Mutual Fund",
    "icici": "ICICI Prudential Mutual Fund",
}

# Fuzzy matching threshold (difflib ratio)
_FUZZY_THRESHOLD: float = 0.60

# Words to strip when normalising for fuzzy/token matching
_NOISE_WORDS = {"direct", "growth", "fund", "the", "an", "a", "of", "and", "in"}


def _normalise(text: str) -> str:
    """Lowercase, strip hyphens/punctuation, collapse whitespace."""
    text = text.lower()
    text = re.sub(r"[-/]", " ", text)       # flexi-cap → flexi cap
    text = re.sub(r"[^a-z0-9 ]", "", text)  # strip other punctuation
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _token_overlap_score(query_norm: str, candidate_norm: str) -> float:
    """
    Return the fraction of meaningful candidate tokens that appear in the query.
    Ignores common noise words (direct, growth, fund, etc.).
    Score = |matching tokens| / |candidate tokens after noise removal|.
    """
    q_tokens = set(query_norm.split())
    c_tokens = [t for t in candidate_norm.split() if t not in _NOISE_WORDS]
    if not c_tokens:
        return 0.0
    matched = sum(1 for t in c_tokens if t in q_tokens)
    return matched / len(c_tokens)


# ──────────────────────────────────────────────────────────────────────────────
# Helper — build candidate tokens from query
# ──────────────────────────────────────────────────────────────────────────────

def _query_lower(query: str) -> str:
    return query.strip().lower()


def _level1_exact(query_lc: str) -> Optional[SchemeMatch]:
    """Level 1 — exact canonical name match (case-insensitive)."""
    for scheme in SCHEME_REGISTRY.values():
        if scheme.canonical_name.lower() in query_lc:
            return SchemeMatch(
                scheme_name=scheme.canonical_name,
                amc_name=scheme.amc_name,
                scheme_identifier=scheme.identifier,
                confidence=1.0,
            )
    return None


def _level2_alias(query_lc: str) -> Optional[SchemeMatch]:
    """Level 2 — alias map lookup (case-insensitive substring match)."""
    # Sort aliases by length descending so longer / more specific aliases win
    sorted_aliases = sorted(ALIAS_MAP.keys(), key=len, reverse=True)
    for alias in sorted_aliases:
        if alias in query_lc:
            identifier = ALIAS_MAP[alias]
            scheme = SCHEME_REGISTRY[identifier]
            return SchemeMatch(
                scheme_name=scheme.canonical_name,
                amc_name=scheme.amc_name,
                scheme_identifier=identifier,
                confidence=0.90,
            )
    return None


def _level3_amc(query_lc: str) -> Optional[SchemeMatch]:
    """
    Level 3 — AMC-level match: returns the *first* scheme for that AMC when
    no specific scheme could be resolved.  Confidence is intentionally low
    (0.60) to signal that scheme disambiguation is incomplete.
    """
    for token, amc_name in _AMC_TOKENS.items():
        if token in query_lc:
            # Pick the first scheme for this AMC as a representative
            for scheme in SCHEME_REGISTRY.values():
                if scheme.amc_name == amc_name:
                    return SchemeMatch(
                        scheme_name=scheme.canonical_name,
                        amc_name=amc_name,
                        scheme_identifier=scheme.identifier,
                        confidence=0.60,
                    )
    return None


def _level4_fuzzy(query_lc: str) -> Optional[SchemeMatch]:
    """
    Level 4 — fuzzy match using :func:`difflib.SequenceMatcher`.
    Scans every alias and canonical name; keeps the best-ratio match above
    *_FUZZY_THRESHOLD*.
    """
    best_ratio = 0.0
    best_scheme: Optional[SchemeDefinition] = None

    # Build all comparison strings: canonical names + all aliases
    candidates: list[tuple[str, SchemeDefinition]] = []
    for scheme in SCHEME_REGISTRY.values():
        candidates.append((scheme.canonical_name.lower(), scheme))
        for alias in scheme.aliases:
            candidates.append((alias.lower(), scheme))

    # Slide a window over the query to find the best substring match
    query_words = query_lc.split()
    for window_size in range(len(query_words), 0, -1):
        for start in range(len(query_words) - window_size + 1):
            window = " ".join(query_words[start : start + window_size])
            for candidate_str, scheme in candidates:
                ratio = difflib.SequenceMatcher(
                    None, window, candidate_str
                ).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_scheme = scheme

    if best_scheme and best_ratio >= _FUZZY_THRESHOLD:
        return SchemeMatch(
            scheme_name=best_scheme.canonical_name,
            amc_name=best_scheme.amc_name,
            scheme_identifier=best_scheme.identifier,
            confidence=round(best_ratio * 0.85, 3),  # deflate slightly
        )
    return None


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def identify_scheme(user_query: str) -> Optional[SchemeMatch]:
    """
    Attempt to resolve *user_query* to a single in-scope scheme using a
    5-level matching hierarchy.

    Returns a :class:`SchemeMatch` on success, ``None`` when no scheme can
    be resolved at any level.

    Matching levels (highest priority first):
      1. Exact canonical name match
      2. Alias map lookup (normalised — handles hyphens/spaces)
      3. AMC-level token match (returns first scheme for that AMC)
      4. Token-overlap match (fraction of scheme words found in query >= 0.70)
      5. Fuzzy match (SequenceMatcher ratio >= 0.60)
    """
    query_lc = _query_lower(user_query)
    query_norm = _normalise(user_query)

    # Level 1: exact canonical name
    match = _level1_exact(query_lc)
    if match:
        return match

    # Level 2: alias lookup — try both raw and normalised query
    match = _level2_alias(query_lc) or _level2_alias(query_norm)
    if match:
        return match

    # Level 3: AMC-level token match
    match = _level3_amc(query_lc)
    if match:
        return match

    # Level 4: token-overlap — catches 'Flexi Cap' vs 'FlexiCap' type mismatches
    best_overlap = 0.0
    best_scheme_tok: Optional[SchemeDefinition] = None
    for scheme in SCHEME_REGISTRY.values():
        # Score against canonical name
        score = _token_overlap_score(query_norm, _normalise(scheme.canonical_name))
        if score > best_overlap:
            best_overlap = score
            best_scheme_tok = scheme
        # Score against each alias
        for alias in scheme.aliases:
            score = _token_overlap_score(query_norm, _normalise(alias))
            if score > best_overlap:
                best_overlap = score
                best_scheme_tok = scheme

    if best_scheme_tok and best_overlap >= 0.70:
        return SchemeMatch(
            scheme_name=best_scheme_tok.canonical_name,
            amc_name=best_scheme_tok.amc_name,
            scheme_identifier=best_scheme_tok.identifier,
            confidence=round(best_overlap * 0.90, 3),
        )

    # Level 5: fuzzy difflib match
    return _level4_fuzzy(query_lc)
