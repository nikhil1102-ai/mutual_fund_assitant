"""
pipeline.py — Query Processing Pipeline Orchestrator

Runs all 6 validation stages in sequence and returns a structured
QueryResult indicating whether the query should proceed to retrieval
or be rejected with a specific reason.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.query.advice_detector import AdviceResult, detect_advice
from src.query.classifier import ClassificationResult, QueryClass, classify
from src.query.performance_detector import PerformanceResult, detect_performance
from src.query.pii_detector import PIIResult, detect_pii
from src.query.scheme_identifier import SchemeMatch, identify_scheme
from src.query.scope_validator import ScopeResult, validate_scope


# ──────────────────────────────────────────────────────────────────────────────
# Result dataclass
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class QueryResult:
    """
    Outcome of the full 6-stage query processing pipeline.

    Fields:
        status          "proceed" | "reject"
        rejection_reason  Set when status=="reject"; one of:
                            "investment_advice"  | "performance_comparison"
                            | "out_of_scope"     | "pii_detected"
        query_class     Classification category (always set)
        scheme_match    Resolved scheme (may be None for statement queries)
        classification  Raw classification result
        scope           Raw scope-validation result
        pii             Raw PII-detection result
        advice          Raw advice-detection result
        performance     Raw performance-detection result
    """
    status: str  # "proceed" | "reject"
    rejection_reason: Optional[str] = None
    query_class: Optional[QueryClass] = None
    scheme_match: Optional[SchemeMatch] = None
    # Raw stage results (useful for debugging / logging)
    classification: Optional[ClassificationResult] = None
    scope: Optional[ScopeResult] = None
    pii: Optional[PIIResult] = None
    advice: Optional[AdviceResult] = None
    performance: Optional[PerformanceResult] = None
    debug_info: dict = field(default_factory=dict)


# ──────────────────────────────────────────────────────────────────────────────
# Public entry point
# ──────────────────────────────────────────────────────────────────────────────

def process_query(user_query: str) -> QueryResult:
    """
    Run all 6 query-processing stages in sequence.

    Stage evaluation order:
      1. classify()          — determine query category
      2. identify_scheme()   — resolve scheme identifier
      3. validate_scope()    — confirm scheme is in registry
      4. detect_pii()        — block queries containing PII
      5. detect_advice()     — block advisory language
      6. detect_performance()— block return-comparison language

    Returns:
        :class:`QueryResult` with ``status="proceed"`` when the query
        passes all stages, or ``status="reject"`` with a populated
        *rejection_reason* when any stage blocks it.
    """
    # Stage 1 — Classify
    cls_result = classify(user_query)
    query_class = cls_result.query_class

    # Early-exit on hard-rejection categories identified by the classifier
    if query_class == QueryClass.INVESTMENT_ADVICE:
        return QueryResult(
            status="reject",
            rejection_reason="investment_advice",
            query_class=query_class,
            classification=cls_result,
        )

    if query_class == QueryClass.PERFORMANCE_COMPARISON:
        return QueryResult(
            status="reject",
            rejection_reason="performance_comparison",
            query_class=query_class,
            classification=cls_result,
        )

    if query_class == QueryClass.OFF_TOPIC:
        return QueryResult(
            status="reject",
            rejection_reason="off_topic",
            query_class=query_class,
            classification=cls_result,
        )

    # Stage 2 — Identify scheme
    scheme_match = identify_scheme(user_query)

    # Stage 3 (early) — Detect PII before scope check so a query that
    # contains PII is always rejected with pii_detected, even when no
    # scheme can be resolved from the text.
    pii_result = detect_pii(user_query)
    if pii_result.has_pii:
        return QueryResult(
            status="reject",
            rejection_reason="pii_detected",
            query_class=query_class,
            scheme_match=scheme_match,
            classification=cls_result,
            pii=pii_result,
        )

    # Stage 3b — Detect performance-comparison language BEFORE scope check.
    # A query mentioning two in-scope schemes for comparison (e.g. "which
    # gives better returns: Nippon Flexi Cap or ICICI Flexicap?") would
    # otherwise pass scope validation and reach retrieval, where it can only
    # fall back.  Catching it here guarantees the correct rejection reason.
    perf_result = detect_performance(user_query)
    if perf_result.has_performance_claim:
        return QueryResult(
            status="reject",
            rejection_reason="performance_comparison",
            query_class=query_class,
            scheme_match=scheme_match,
            classification=cls_result,
            pii=pii_result,
            performance=perf_result,
        )

    # Stage 4 — Validate scope
    scope_result = validate_scope(scheme_match, query_class)
    if not scope_result.is_in_scope:
        return QueryResult(
            status="reject",
            rejection_reason=scope_result.reason,
            query_class=query_class,
            scheme_match=scheme_match,
            classification=cls_result,
            scope=scope_result,
            pii=pii_result,
        )

    # Stage 5 — Detect advice language (second pass, catches phrasing the
    # classifier might have scored as FACTUAL with low confidence)
    advice_result = detect_advice(user_query)
    if advice_result.has_advice:
        return QueryResult(
            status="reject",
            rejection_reason="investment_advice",
            query_class=query_class,
            scheme_match=scheme_match,
            classification=cls_result,
            scope=scope_result,
            pii=pii_result,
            advice=advice_result,
        )

    # Stage 6 — Second-pass performance check (catches edge cases not blocked above)
    perf_result = detect_performance(user_query)
    if perf_result.has_performance_claim:
        return QueryResult(
            status="reject",
            rejection_reason="performance_comparison",
            query_class=query_class,
            scheme_match=scheme_match,
            classification=cls_result,
            scope=scope_result,
            pii=pii_result,
            advice=advice_result,
            performance=perf_result,
        )

    # All stages passed — proceed to retrieval
    return QueryResult(
        status="proceed",
        query_class=query_class,
        scheme_match=scheme_match,
        classification=cls_result,
        scope=scope_result,
        pii=pii_result,
        advice=advice_result,
        performance=perf_result,
    )
