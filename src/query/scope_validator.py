"""
scope_validator.py — Stage 3: Scope Validation

Validates that the resolved scheme (if any) is within the 10-scheme registry.
Statement and general/greeting queries are allowed to proceed without a
scheme match — they are AMC-agnostic procedural queries.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.config.schemes import SCHEME_REGISTRY
from src.query.classifier import QueryClass
from src.query.scheme_identifier import SchemeMatch

# Categories that may proceed without a specific scheme match
_SCHEME_OPTIONAL_CATEGORIES = {
    QueryClass.STATEMENT,
    QueryClass.GREETING,
    QueryClass.OFF_TOPIC,
}


@dataclass
class ScopeResult:
    """Outcome of scope validation."""
    is_in_scope: bool
    reason: Optional[str] = None  # populated when is_in_scope=False


def validate_scope(
    scheme_match: Optional[SchemeMatch],
    query_class: QueryClass,
) -> ScopeResult:
    """
    Validate that the query is within system scope.

    Rules:
    - If *query_class* is STATEMENT, GREETING, or OFF_TOPIC:
        → always in-scope (scheme_match is not required).
    - If *query_class* is FACTUAL, ELSS, INVESTMENT_ADVICE, or
      PERFORMANCE_COMPARISON and *scheme_match* is None:
        → out_of_scope (no scheme could be resolved).
    - If *scheme_match* is resolved but its identifier is not in
      SCHEME_REGISTRY:
        → out_of_scope (scheme is not one of the 10 supported schemes).
    - Otherwise:
        → in-scope.

    Note: INVESTMENT_ADVICE and PERFORMANCE_COMPARISON will already have
    been rejected by Stages 5/6 of the pipeline; scope validation here
    adds a second line of defence.
    """
    # Categories that don't require a scheme
    if query_class in _SCHEME_OPTIONAL_CATEGORIES:
        return ScopeResult(is_in_scope=True)

    # Scheme-required categories: need a resolved match
    if scheme_match is None:
        return ScopeResult(
            is_in_scope=False,
            reason="out_of_scope",
        )

    # Verify the resolved identifier is in the registry
    if scheme_match.scheme_identifier not in SCHEME_REGISTRY:
        return ScopeResult(
            is_in_scope=False,
            reason="out_of_scope",
        )

    return ScopeResult(is_in_scope=True)
