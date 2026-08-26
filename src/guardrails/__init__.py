# guardrails package — Phase 5: Guardrail & Validation Layer
from src.guardrails.grounding_validator import validate_grounding, GROUNDING_THRESHOLD
from src.guardrails.source_validator import validate_source, SourceValidationResult
from src.guardrails.length_validator import validate_length, LengthValidationResult, MAX_SENTENCES
from src.guardrails.pii_scrubber import scrub_pii, ScrubResult
from src.guardrails.advice_validator import validate_advice, AdviceValidationResult, ADVICE_REFUSAL_TEXT
from src.guardrails.performance_validator import validate_performance, PerformanceValidationResult, PERFORMANCE_REFUSAL_TEXT
from src.guardrails.scope_validator import validate_scope, ScopeValidationResult, SCOPE_LIMITATION_TEXT
from src.guardrails.pipeline import run_guardrails, GuardrailResult, FALLBACK_ANSWER

__all__ = [
    "validate_grounding", "GROUNDING_THRESHOLD",
    "validate_source", "SourceValidationResult",
    "validate_length", "LengthValidationResult", "MAX_SENTENCES",
    "scrub_pii", "ScrubResult",
    "validate_advice", "AdviceValidationResult", "ADVICE_REFUSAL_TEXT",
    "validate_performance", "PerformanceValidationResult", "PERFORMANCE_REFUSAL_TEXT",
    "validate_scope", "ScopeValidationResult", "SCOPE_LIMITATION_TEXT",
    "run_guardrails", "GuardrailResult", "FALLBACK_ANSWER",
]
