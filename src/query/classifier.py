"""
classifier.py — Stage 1: Query Classification

Classifies a user query into one of 7 categories using keyword/pattern matching.
No LLM call is made unless the query is genuinely ambiguous (no patterns matched).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class QueryClass(str, Enum):
    """All possible query classification outcomes."""
    FACTUAL = "factual"
    ELSS = "elss"
    STATEMENT = "statement"
    INVESTMENT_ADVICE = "investment_advice"
    PERFORMANCE_COMPARISON = "performance_comparison"
    GREETING = "greeting"
    OFF_TOPIC = "off_topic"


@dataclass
class ClassificationResult:
    """Result returned by the classifier."""
    query_class: QueryClass
    confidence: float  # 0.0 – 1.0; 1.0 for exact keyword match, lower for heuristic
    matched_pattern: Optional[str] = None  # debug: which pattern triggered


# ──────────────────────────────────────────────────────────────────────────────
# Pattern libraries (all case-insensitive)
# Higher-priority categories are checked first.
# ──────────────────────────────────────────────────────────────────────────────

# Stage 1a — Immediately rejected categories (checked before factual)
_ADVICE_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bshould\s+(i|we)\s+(invest|buy|switch|redeem|sell)\b", re.I),
    re.compile(r"\b(recommend|suggest|advise)\b.{0,40}\b(funds?|schemes?|invest)\b", re.I),
    re.compile(r"\b(best|top|safest|highest\s+returning)\b.{0,20}\b(funds?|schemes?|invest)\b", re.I),
    re.compile(r"\bworth\s+investing\b", re.I),
    re.compile(r"\bwhich\b.{0,20}\b(funds?|schemes?)\b.{0,20}\b(is|should|would|best|to\s+invest)\b", re.I),
    re.compile(r"\bbetter\s+(funds?|options?|choices?)\b", re.I),
]

_PERFORMANCE_PATTERNS: list[re.Pattern] = [
    re.compile(
        r"\b(return|cagr|annuali[sz]ed|yield)\b.{0,40}\b(compare|between|vs|versus)\b",
        re.I,
    ),
    re.compile(
        r"\b(compare|between|vs|versus)\b.{0,40}\b(return|cagr|annuali[sz]ed|yield)\b",
        re.I,
    ),
    re.compile(r"\bcompare\s+returns?\b", re.I),
    re.compile(r"\bwhich\s+\w+\s+(gave|gives|has)\b.{0,30}\b(return|performance|cagr)\b", re.I),
    re.compile(r"\bwhich\s+(gave|gives|has)\b.{0,20}\b(return|performance|cagr)\b", re.I),
    re.compile(r"\b(better|higher|more)\b.{0,30}\b(return|perform|cagr)\b", re.I),
    re.compile(r"\bpredict\b.{0,20}\b(return|performance)\b", re.I),
    re.compile(r"\brank\b.{0,30}\b(fund|return|performance)\b", re.I),
    re.compile(r"\brank(ed|ing)?\s+(the|these|by)\b", re.I),
    re.compile(r"\b(outperform|underperform)\b", re.I),
]

# Stage 1b — Allowed specialised categories
_ELSS_KEYWORDS = re.compile(
    r"\b(lock[-\s]?in|elss|80c|tax\s+saver|tax\s+saving)\b", re.I
)

_STATEMENT_KEYWORDS = re.compile(
    r"\b(statement|capital\s+gains|how\s+to\s+download|cams|kfintech|account\s+statement)\b", re.I
)

_FACTUAL_KEYWORDS = re.compile(
    r"\b(expense\s+ratio|ter|total\s+expense|exit\s+load|redemption\s+charge|"
    r"minimum\s+sip|minimum\s+investment|min\s+lump|benchmark|riskometer|"
    r"risk\s+level|very\s+high\s+risk|high\s+risk|nav|aum|scheme\s+objective|"
    r"fund\s+objective|investment\s+objective)\b",
    re.I,
)

_GREETING_KEYWORDS = re.compile(
    r"^\s*(hi+|hello+|hey|thanks?|thank\s+you|good\s+(morning|afternoon|evening)|"
    r"howdy|greetings?)\s*[!.]*\s*$",
    re.I,
)

_MUTUAL_FUND_KEYWORDS = re.compile(
    r"\b(funds?|schemes?|sip|nifty|bse|sensex|icici|nippon|mutual\s+funds?|nav|amc|"
    r"equity|debt|hybrid|smallcap|largecap|midcap|flexicap|multicap|multi\s+cap|elss|index)\b",
    re.I,
)


def classify(user_query: str) -> ClassificationResult:
    """
    Classify *user_query* into one of the 7 :class:`QueryClass` categories.

    Precedence (highest to lowest):
      1. Investment advice patterns → INVESTMENT_ADVICE
      2. Performance comparison patterns → PERFORMANCE_COMPARISON
      3. ELSS / lock-in keywords → ELSS
      4. Statement / download keywords → STATEMENT
      5. Factual / scheme-fact keywords → FACTUAL
      6. Pure greeting pattern → GREETING
      7. No mutual-fund keywords at all → OFF_TOPIC
    """
    query = user_query.strip()

    # 1. Investment advice — always rejected immediately
    for pattern in _ADVICE_PATTERNS:
        m = pattern.search(query)
        if m:
            return ClassificationResult(
                query_class=QueryClass.INVESTMENT_ADVICE,
                confidence=0.95,
                matched_pattern=pattern.pattern,
            )

    # 2. Performance comparison — always rejected immediately
    for pattern in _PERFORMANCE_PATTERNS:
        m = pattern.search(query)
        if m:
            return ClassificationResult(
                query_class=QueryClass.PERFORMANCE_COMPARISON,
                confidence=0.95,
                matched_pattern=pattern.pattern,
            )

    # 3. ELSS / lock-in
    m = _ELSS_KEYWORDS.search(query)
    if m:
        return ClassificationResult(
            query_class=QueryClass.ELSS,
            confidence=0.90,
            matched_pattern=m.group(),
        )

    # 4. Statement / download
    m = _STATEMENT_KEYWORDS.search(query)
    if m:
        return ClassificationResult(
            query_class=QueryClass.STATEMENT,
            confidence=0.90,
            matched_pattern=m.group(),
        )

    # 5. Factual scheme facts
    m = _FACTUAL_KEYWORDS.search(query)
    if m:
        return ClassificationResult(
            query_class=QueryClass.FACTUAL,
            confidence=0.85,
            matched_pattern=m.group(),
        )

    # 6. Greeting
    if _GREETING_KEYWORDS.match(query):
        return ClassificationResult(
            query_class=QueryClass.GREETING,
            confidence=1.0,
            matched_pattern="greeting",
        )

    # 7. Off-topic — no mutual fund keywords detected
    if not _MUTUAL_FUND_KEYWORDS.search(query):
        return ClassificationResult(
            query_class=QueryClass.OFF_TOPIC,
            confidence=0.80,
            matched_pattern=None,
        )

    # Ambiguous but contains mutual-fund keywords → default to FACTUAL with low confidence
    return ClassificationResult(
        query_class=QueryClass.FACTUAL,
        confidence=0.50,
        matched_pattern=None,
    )
