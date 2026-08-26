"""
schemes.py — 11 Scheme Registry
Defines the full canonical metadata for every in-scope mutual fund scheme,
including the alias map consumed by Phase 3's scheme_identifier.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class SchemeDefinition:
    """Complete metadata for a single in-scope mutual fund scheme."""
    canonical_name: str          # Full official scheme name
    amc_name: str                # AMC (asset management company) full name
    identifier: str              # Slug used throughout the system (primary key)
    groww_url: str               # Reference Groww URL (scheme identification only)
    aliases: List[str] = field(default_factory=list)  # Alternative names / short names


# ──────────────────────────────────────────────────────────────────────────────
# 10 Scheme Registry
# ──────────────────────────────────────────────────────────────────────────────

SCHEME_REGISTRY: Dict[str, SchemeDefinition] = {
    # ── ICICI Prudential Mutual Fund ──────────────────────────────────────────
    "icici-large-cap": SchemeDefinition(
        canonical_name="ICICI Prudential Large Cap Fund – Direct Growth",
        amc_name="ICICI Prudential Mutual Fund",
        identifier="icici-large-cap",
        groww_url="https://groww.in/mutual-funds/icici-prudential-large-cap-fund-direct-growth",
        aliases=[
            "ICICI Large Cap",
            "ICICI Pru Large Cap",
            "ICICI Prudential Large Cap",
        ],
    ),
    "icici-flexicap": SchemeDefinition(
        canonical_name="ICICI Prudential Flexicap Fund – Direct Growth",
        amc_name="ICICI Prudential Mutual Fund",
        identifier="icici-flexicap",
        groww_url="https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
        aliases=[
            "ICICI Flexicap",
            "ICICI Pru Flexicap",
            "ICICI Prudential Flexicap",
            "ICICI Flexi Cap",
            "ICICI Flexi-Cap",
        ],
    ),
    "icici-multicap": SchemeDefinition(
        canonical_name="ICICI Prudential Multicap Fund – Direct Growth",
        amc_name="ICICI Prudential Mutual Fund",
        identifier="icici-multicap",
        groww_url="https://groww.in/mutual-funds/icici-prudential-multicap-fund-direct-growth",
        aliases=[
            "ICICI Multicap",
            "ICICI Pru Multicap",
            "ICICI Prudential Multicap",
        ],
    ),
    "icici-nifty-largemidcap-250": SchemeDefinition(
        canonical_name="ICICI Prudential Nifty LargeMidcap 250 Index Fund – Direct Growth",
        amc_name="ICICI Prudential Mutual Fund",
        identifier="icici-nifty-largemidcap-250",
        groww_url="https://groww.in/mutual-funds/icici-prudential-nifty-500-index-fund-direct-growth",
        aliases=[
            "ICICI LargeMidcap 250",
            "ICICI Nifty LargeMidcap",
            "ICICI Prudential LargeMidcap 250",
            "ICICI Nifty LargeMidcap 250",
        ],
    ),
    "icici-balanced-hybrid": SchemeDefinition(
        canonical_name="ICICI Prudential Balanced Hybrid Fund – Direct Growth",
        amc_name="ICICI Prudential Mutual Fund",
        identifier="icici-balanced-hybrid",
        groww_url="https://groww.in/mutual-funds/icici-prudential-balanced-hybrid-fund-direct-growth",
        aliases=[
            "ICICI Balanced Hybrid",
            "ICICI Pru Balanced",
            "ICICI Prudential Balanced Hybrid",
        ],
    ),

    # ── Nippon India Mutual Fund ──────────────────────────────────────────────
    "nippon-large-cap": SchemeDefinition(
        canonical_name="Nippon India Large Cap Fund – Direct Growth",
        amc_name="Nippon India Mutual Fund",
        identifier="nippon-large-cap",
        groww_url="https://groww.in/mutual-funds/nippon-india-large-cap-fund-direct-growth",
        aliases=[
            "Nippon Large Cap",
            "Nippon India Large Cap",
        ],
    ),
    "nippon-flexi-cap": SchemeDefinition(
        canonical_name="Nippon India Flexi Cap Fund – Direct Growth",
        amc_name="Nippon India Mutual Fund",
        identifier="nippon-flexi-cap",
        groww_url="https://groww.in/mutual-funds/nippon-india-flexi-cap-fund-direct-growth",
        aliases=[
            "Nippon Flexi Cap",
            "Nippon India Flexi Cap",
        ],
    ),
    "nippon-tax-saver-elss": SchemeDefinition(
        canonical_name="Nippon India Tax Saver ELSS Fund – Direct Growth",
        amc_name="Nippon India Mutual Fund",
        identifier="nippon-tax-saver-elss",
        groww_url="https://groww.in/mutual-funds/nippon-india-elss-tax-saver-fund-direct-growth",
        aliases=[
            "Nippon ELSS",
            "Nippon Tax Saver",
            "Nippon India ELSS",
            "Nippon India Tax Saver",
        ],
    ),
    "nippon-nifty-smallcap-250": SchemeDefinition(
        canonical_name="Nippon India Nifty Smallcap 250 Index Fund – Direct Growth",
        amc_name="Nippon India Mutual Fund",
        identifier="nippon-nifty-smallcap-250",
        groww_url="https://groww.in/mutual-funds/nippon-india-nifty-smallcap-250-index-fund-direct-growth",
        aliases=[
            "Nippon Smallcap 250",
            "Nippon Nifty Smallcap",
            "Nippon India Smallcap 250",
        ],
    ),
    "nippon-nifty-500-momentum-50": SchemeDefinition(
        canonical_name="Nippon India Nifty 500 Momentum 50 Index Fund – Direct Growth",
        amc_name="Nippon India Mutual Fund",
        identifier="nippon-nifty-500-momentum-50",
        groww_url="https://groww.in/mutual-funds/nippon-india-nifty-500-momentum-50-index-fund-direct-growth",
        aliases=[
            "Nippon Momentum 50",
            "Nippon 500 Momentum",
            "Nippon India Momentum 50",
            "Nippon Nifty 500 Momentum",
        ],
    ),
    "nippon-multicap": SchemeDefinition(
        canonical_name="Nippon India Multi Cap Fund – Direct Growth",
        amc_name="Nippon India Mutual Fund",
        identifier="nippon-multicap",
        groww_url="https://groww.in/mutual-funds/nippon-india-multi-cap-fund-direct-growth",
        aliases=[
            "Nippon Multi Cap",
            "Nippon India Multi Cap",
            "Nippon Multicap",
            "Nippon India Multicap",
        ],
    ),
}

# ──────────────────────────────────────────────────────────────────────────────
# Flat alias → identifier map  (consumed by scheme_identifier.py in Phase 3)
# ──────────────────────────────────────────────────────────────────────────────

ALIAS_MAP: Dict[str, str] = {}
for _scheme in SCHEME_REGISTRY.values():
    for _alias in _scheme.aliases:
        ALIAS_MAP[_alias.lower()] = _scheme.identifier
    # Also register the canonical name itself as a lookup key
    ALIAS_MAP[_scheme.canonical_name.lower()] = _scheme.identifier


def get_scheme(identifier: str) -> Optional[SchemeDefinition]:
    """Return a SchemeDefinition by its slug identifier, or None if not found."""
    return SCHEME_REGISTRY.get(identifier)


def resolve_alias(alias: str) -> Optional[str]:
    """Return the scheme identifier for a given alias string (case-insensitive)."""
    return ALIAS_MAP.get(alias.strip().lower())


def all_identifiers() -> List[str]:
    """Return the list of all 10 scheme identifier slugs."""
    return list(SCHEME_REGISTRY.keys())


def all_groww_urls() -> Dict[str, str]:
    """Return a mapping of identifier → Groww URL for all 10 schemes."""
    return {sid: s.groww_url for sid, s in SCHEME_REGISTRY.items()}
