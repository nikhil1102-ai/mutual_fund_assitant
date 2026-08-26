# query package — Phase 3: Query Processing Pipeline
from src.query.classifier import QueryClass, ClassificationResult, classify
from src.query.scheme_identifier import SchemeMatch, identify_scheme
from src.query.scope_validator import ScopeResult, validate_scope
from src.query.pii_detector import PIIResult, detect_pii
from src.query.advice_detector import AdviceResult, detect_advice
from src.query.performance_detector import PerformanceResult, detect_performance
from src.query.pipeline import QueryResult, process_query

__all__ = [
    "QueryClass",
    "ClassificationResult",
    "classify",
    "SchemeMatch",
    "identify_scheme",
    "ScopeResult",
    "validate_scope",
    "PIIResult",
    "detect_pii",
    "AdviceResult",
    "detect_advice",
    "PerformanceResult",
    "detect_performance",
    "QueryResult",
    "process_query",
]
