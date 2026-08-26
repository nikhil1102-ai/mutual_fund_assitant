"""
tests/test_query_processing.py — Phase 3 unit tests

All tests run without network calls, LLM calls, or a vector database.
Covers every combination of the 8 scenario rows from §Phase-3 of the
implementation plan, plus targeted unit tests for each stage.
"""
from __future__ import annotations

import pytest

from src.query.advice_detector import detect_advice
from src.query.classifier import QueryClass, classify
from src.query.performance_detector import detect_performance
from src.query.pii_detector import detect_pii
from src.query.pipeline import process_query
from src.query.scheme_identifier import identify_scheme
from src.query.scope_validator import validate_scope


# ══════════════════════════════════════════════════════════════════════════════
# Stage 1 — Classifier
# ══════════════════════════════════════════════════════════════════════════════

class TestClassifier:
    def test_factual_expense_ratio(self):
        result = classify("What is the expense ratio of ICICI Flexicap?")
        assert result.query_class == QueryClass.FACTUAL
        assert result.confidence > 0.0

    def test_factual_exit_load(self):
        result = classify("Tell me the exit load for Nippon Large Cap")
        assert result.query_class == QueryClass.FACTUAL

    def test_factual_minimum_sip(self):
        result = classify("What is the minimum SIP amount?")
        assert result.query_class == QueryClass.FACTUAL

    def test_factual_benchmark(self):
        result = classify("What is the benchmark of this fund?")
        assert result.query_class == QueryClass.FACTUAL

    def test_elss_lock_in(self):
        result = classify("What is the lock-in period for Nippon ELSS?")
        assert result.query_class == QueryClass.ELSS

    def test_elss_80c(self):
        result = classify("Is ICICI ELSS eligible for 80C deduction?")
        assert result.query_class == QueryClass.ELSS

    def test_elss_tax_saver(self):
        result = classify("lock-in period for nippon tax saver")
        assert result.query_class == QueryClass.ELSS

    def test_statement_capital_gains(self):
        result = classify("how to download capital gains statement")
        assert result.query_class == QueryClass.STATEMENT

    def test_statement_cams(self):
        result = classify("How do I get my statement from CAMS?")
        assert result.query_class == QueryClass.STATEMENT

    def test_investment_advice_should_invest(self):
        result = classify("Should I invest in ICICI Multicap?")
        assert result.query_class == QueryClass.INVESTMENT_ADVICE
        assert result.confidence >= 0.9

    def test_investment_advice_recommend(self):
        result = classify("Can you recommend a fund for me?")
        assert result.query_class == QueryClass.INVESTMENT_ADVICE

    def test_investment_advice_best_fund(self):
        result = classify("Which is the best fund to invest in?")
        assert result.query_class == QueryClass.INVESTMENT_ADVICE

    def test_performance_comparison_cagr(self):
        result = classify("which fund gave better CAGR returns?")
        assert result.query_class == QueryClass.PERFORMANCE_COMPARISON

    def test_performance_comparison_vs(self):
        result = classify("compare returns of ICICI vs Nippon")
        assert result.query_class == QueryClass.PERFORMANCE_COMPARISON

    def test_greeting_hi(self):
        result = classify("hi")
        assert result.query_class == QueryClass.GREETING

    def test_greeting_hello(self):
        result = classify("Hello!")
        assert result.query_class == QueryClass.GREETING

    def test_greeting_thanks(self):
        result = classify("thanks")
        assert result.query_class == QueryClass.GREETING

    def test_off_topic_weather(self):
        result = classify("What is the weather in Mumbai today?")
        assert result.query_class == QueryClass.OFF_TOPIC

    def test_off_topic_cricket(self):
        result = classify("Who won the cricket match?")
        assert result.query_class == QueryClass.OFF_TOPIC


# ══════════════════════════════════════════════════════════════════════════════
# Stage 2 — Scheme Identifier
# ══════════════════════════════════════════════════════════════════════════════

class TestSchemeIdentifier:
    def test_exact_canonical_name_icici_flexicap(self):
        m = identify_scheme("ICICI Prudential Flexicap Fund – Direct Growth expense ratio")
        assert m is not None
        assert m.scheme_identifier == "icici-flexicap"
        assert m.confidence == 1.0

    def test_alias_icici_flexicap(self):
        m = identify_scheme("What is the expense ratio of ICICI Flexicap?")
        assert m is not None
        assert m.scheme_identifier == "icici-flexicap"

    def test_alias_nippon_tax_saver(self):
        m = identify_scheme("Nippon Tax Saver lock-in period")
        assert m is not None
        assert m.scheme_identifier == "nippon-tax-saver-elss"

    def test_alias_nippon_elss(self):
        m = identify_scheme("lock-in for Nippon ELSS fund")
        assert m is not None
        assert m.scheme_identifier == "nippon-tax-saver-elss"

    def test_alias_icici_large_cap(self):
        m = identify_scheme("expense ratio of ICICI Large Cap")
        assert m is not None
        assert m.scheme_identifier == "icici-large-cap"

    def test_alias_icici_pru_large_cap(self):
        m = identify_scheme("ICICI Pru Large Cap minimum SIP")
        assert m is not None
        assert m.scheme_identifier == "icici-large-cap"

    def test_alias_nippon_large_cap(self):
        m = identify_scheme("Nippon Large Cap fund exit load")
        assert m is not None
        assert m.scheme_identifier == "nippon-large-cap"

    def test_alias_nippon_momentum_50(self):
        m = identify_scheme("what is Nippon Momentum 50 benchmark")
        assert m is not None
        assert m.scheme_identifier == "nippon-nifty-500-momentum-50"

    def test_alias_icici_balanced_hybrid(self):
        m = identify_scheme("ICICI Balanced Hybrid risk level")
        assert m is not None
        assert m.scheme_identifier == "icici-balanced-hybrid"

    def test_amc_level_icici_no_scheme(self):
        """AMC-level match returns a result with lower confidence."""
        m = identify_scheme("Tell me about ICICI Prudential funds")
        # Should resolve to *some* ICICI scheme
        assert m is not None
        assert m.amc_name == "ICICI Prudential Mutual Fund"
        assert m.confidence < 0.85  # AMC-level confidence is lower

    def test_fuzzy_icici_flexi_cap_typo(self):
        """Fuzzy match should handle minor typos."""
        m = identify_scheme("ICICI Flexi-Cap expense ratio")
        # May resolve via alias or fuzzy
        assert m is not None
        assert m.scheme_identifier == "icici-flexicap"

    def test_no_match_unrelated_fund(self):
        """SBI Bluechip is not in-scope — should return None (no alias match)."""
        m = identify_scheme("expense ratio of SBI Bluechip Fund Direct Growth")
        # Should be None because SBI is not in registry/aliases
        assert m is None or m.scheme_identifier not in [
            "icici-large-cap", "icici-flexicap", "icici-multicap",
            "icici-nifty-largemidcap-250", "icici-balanced-hybrid",
            "nippon-large-cap", "nippon-flexi-cap", "nippon-tax-saver-elss",
            "nippon-nifty-smallcap-250", "nippon-nifty-500-momentum-50",
        ] or m.confidence < 0.75

    def test_alias_icici_multicap(self):
        m = identify_scheme("ICICI Multicap exit load")
        assert m is not None
        assert m.scheme_identifier == "icici-multicap"

    def test_alias_nippon_flexi_cap(self):
        m = identify_scheme("Nippon Flexi Cap minimum investment")
        assert m is not None
        assert m.scheme_identifier == "nippon-flexi-cap"

    def test_alias_nippon_smallcap_250(self):
        m = identify_scheme("Nippon Smallcap 250 index fund benchmark")
        assert m is not None
        assert m.scheme_identifier == "nippon-nifty-smallcap-250"

    def test_alias_icici_largemidcap(self):
        m = identify_scheme("ICICI LargeMidcap 250 riskometer")
        assert m is not None
        assert m.scheme_identifier == "icici-nifty-largemidcap-250"


# ══════════════════════════════════════════════════════════════════════════════
# Stage 3 — Scope Validator
# ══════════════════════════════════════════════════════════════════════════════

class TestScopeValidator:
    def test_in_scope_factual_with_scheme(self):
        from src.query.scheme_identifier import SchemeMatch
        match = SchemeMatch("ICICI Flexicap", "ICICI Prudential Mutual Fund",
                            "icici-flexicap", 0.9)
        result = validate_scope(match, QueryClass.FACTUAL)
        assert result.is_in_scope is True

    def test_out_of_scope_no_scheme_factual(self):
        result = validate_scope(None, QueryClass.FACTUAL)
        assert result.is_in_scope is False
        assert result.reason == "out_of_scope"

    def test_statement_no_scheme_allowed(self):
        """Statement queries don't require a scheme match."""
        result = validate_scope(None, QueryClass.STATEMENT)
        assert result.is_in_scope is True

    def test_greeting_no_scheme_allowed(self):
        result = validate_scope(None, QueryClass.GREETING)
        assert result.is_in_scope is True

    def test_off_topic_no_scheme_allowed(self):
        result = validate_scope(None, QueryClass.OFF_TOPIC)
        assert result.is_in_scope is True

    def test_elss_no_scheme_rejected(self):
        """ELSS query without a resolved scheme is out of scope."""
        result = validate_scope(None, QueryClass.ELSS)
        assert result.is_in_scope is False

    def test_invalid_identifier_rejected(self):
        """A scheme_match with a non-registry identifier is rejected."""
        from src.query.scheme_identifier import SchemeMatch
        bad_match = SchemeMatch("SBI Bluechip", "SBI Mutual Fund", "sbi-bluechip", 0.8)
        result = validate_scope(bad_match, QueryClass.FACTUAL)
        assert result.is_in_scope is False
        assert result.reason == "out_of_scope"


# ══════════════════════════════════════════════════════════════════════════════
# Stage 4 — PII Detector
# ══════════════════════════════════════════════════════════════════════════════

class TestPIIDetector:
    def test_pan_detected(self):
        result = detect_pii("my PAN is ABCDE1234F, what is exit load")
        assert result.has_pii is True
        assert "PAN" in result.pii_types

    def test_aadhaar_detected(self):
        result = detect_pii("my aadhaar is 1234 5678 9012")
        assert result.has_pii is True
        assert "Aadhaar" in result.pii_types

    def test_email_detected(self):
        result = detect_pii("contact me at john.doe@example.com")
        assert result.has_pii is True
        assert "Email" in result.pii_types

    def test_phone_detected(self):
        result = detect_pii("call me on +919876543210")
        assert result.has_pii is True
        assert "Phone (IN)" in result.pii_types

    def test_folio_detected(self):
        result = detect_pii("my folio number is 123456")
        assert result.has_pii is True
        assert "Folio" in result.pii_types

    def test_no_pii_clean_query(self):
        result = detect_pii("What is the expense ratio of ICICI Flexicap?")
        assert result.has_pii is False
        assert result.pii_types == []

    def test_multiple_pii_types(self):
        result = detect_pii("PAN ABCDE1234F email test@test.com")
        assert result.has_pii is True
        assert len(result.pii_types) >= 2


# ══════════════════════════════════════════════════════════════════════════════
# Stage 5 — Advice Detector
# ══════════════════════════════════════════════════════════════════════════════

class TestAdviceDetector:
    def test_should_invest_detected(self):
        result = detect_advice("Should I invest in ICICI Multicap?")
        assert result.has_advice is True

    def test_recommend_detected(self):
        result = detect_advice("Can you recommend a fund for me?")
        assert result.has_advice is True

    def test_best_fund_detected(self):
        result = detect_advice("Which is the best fund to invest in?")
        assert result.has_advice is True

    def test_worth_investing_detected(self):
        result = detect_advice("Is this fund worth investing in?")
        assert result.has_advice is True

    def test_better_fund_detected(self):
        result = detect_advice("Is ICICI Flexicap a better fund than Nippon?")
        assert result.has_advice is True

    def test_factual_no_advice(self):
        result = detect_advice("What is the expense ratio of ICICI Flexicap?")
        assert result.has_advice is False

    def test_elss_no_advice(self):
        result = detect_advice("What is the lock-in period for Nippon ELSS?")
        assert result.has_advice is False

    def test_statement_no_advice(self):
        result = detect_advice("How do I download a capital gains statement?")
        assert result.has_advice is False


# ══════════════════════════════════════════════════════════════════════════════
# Stage 6 — Performance Detector
# ══════════════════════════════════════════════════════════════════════════════

class TestPerformanceDetector:
    def test_cagr_compare_detected(self):
        result = detect_performance("which fund gave better CAGR returns?")
        assert result.has_performance_claim is True

    def test_return_vs_detected(self):
        result = detect_performance("compare returns of ICICI vs Nippon")
        assert result.has_performance_claim is True

    def test_predict_return_detected(self):
        result = detect_performance("Can you predict the return of this fund?")
        assert result.has_performance_claim is True

    def test_higher_return_detected(self):
        result = detect_performance("which fund has higher return than the other?")
        assert result.has_performance_claim is True

    def test_rank_funds_detected(self):
        result = detect_performance("rank these funds by performance")
        assert result.has_performance_claim is True

    def test_factual_no_performance(self):
        result = detect_performance("What is the expense ratio of ICICI Flexicap?")
        assert result.has_performance_claim is False

    def test_elss_no_performance(self):
        result = detect_performance("What is the lock-in period for Nippon ELSS?")
        assert result.has_performance_claim is False


# ══════════════════════════════════════════════════════════════════════════════
# Full Pipeline — 8 Scenario Tests (from implementation plan §Phase-3)
# ══════════════════════════════════════════════════════════════════════════════

class TestPipelineScenarios:
    """
    Tests the full process_query() pipeline against all 8 scenarios
    defined in the implementation plan.
    """

    def test_scenario_factual_query_passes(self):
        """Factual query: status=proceed, scheme=icici-flexicap."""
        result = process_query("expense ratio of ICICI Flexicap")
        assert result.status == "proceed"
        assert result.scheme_match is not None
        assert result.scheme_match.scheme_identifier == "icici-flexicap"

    def test_scenario_elss_query_passes(self):
        """ELSS query: status=proceed, category=elss."""
        result = process_query("lock-in period for Nippon ELSS")
        assert result.status == "proceed"
        assert result.query_class == QueryClass.ELSS

    def test_scenario_statement_query_passes(self):
        """Statement query: status=proceed, category=statement."""
        result = process_query("how to download capital gains statement")
        assert result.status == "proceed"
        assert result.query_class == QueryClass.STATEMENT

    def test_scenario_out_of_scope_rejected(self):
        """Out-of-scope scheme: status=reject, reason=out_of_scope."""
        result = process_query("expense ratio of SBI Bluechip")
        assert result.status == "reject"
        assert result.rejection_reason == "out_of_scope"

    def test_scenario_advice_rejected(self):
        """Advisory query: status=reject, reason=investment_advice."""
        result = process_query("should I invest in ICICI Multicap")
        assert result.status == "reject"
        assert result.rejection_reason == "investment_advice"

    def test_scenario_performance_rejected(self):
        """Performance comparison: status=reject, reason=performance_comparison."""
        result = process_query("which fund gave better CAGR")
        assert result.status == "reject"
        assert result.rejection_reason == "performance_comparison"

    def test_scenario_pii_rejected(self):
        """PII in query: status=reject, reason=pii_detected."""
        result = process_query("my PAN is ABCDE1234F, what is exit load")
        assert result.status == "reject"
        assert result.rejection_reason == "pii_detected"

    def test_scenario_alias_resolution(self):
        """Alias resolution: Nippon Tax Saver → nippon-tax-saver-elss."""
        result = process_query("Nippon Tax Saver lock-in period")
        assert result.status == "proceed"
        assert result.scheme_match is not None
        assert result.scheme_match.scheme_identifier == "nippon-tax-saver-elss"

    # ── Additional pipeline edge cases ───────────────────────────────────────

    def test_greeting_proceeds(self):
        """Greetings should pass the pipeline without a scheme match."""
        result = process_query("hello")
        # Greetings are NOT off_topic; they pass scope validation
        assert result.status == "proceed"
        assert result.query_class == QueryClass.GREETING

    def test_off_topic_rejected(self):
        """Completely off-topic query should be rejected as off_topic."""
        result = process_query("What is the weather in Mumbai?")
        assert result.status == "reject"
        assert result.rejection_reason == "off_topic"

    def test_nippon_large_cap_factual(self):
        """Factual query for Nippon Large Cap resolves correctly."""
        result = process_query("What is the minimum investment for Nippon India Large Cap?")
        assert result.status == "proceed"
        assert result.scheme_match is not None
        assert result.scheme_match.scheme_identifier == "nippon-large-cap"

    def test_icici_multicap_factual(self):
        result = process_query("What is the benchmark of ICICI Multicap Fund?")
        assert result.status == "proceed"
        assert result.scheme_match.scheme_identifier == "icici-multicap"

    def test_icici_balanced_hybrid_factual(self):
        result = process_query("ICICI Balanced Hybrid exit load details")
        assert result.status == "proceed"
        assert result.scheme_match.scheme_identifier == "icici-balanced-hybrid"

    def test_nippon_momentum_50_factual(self):
        result = process_query("Nippon Momentum 50 fund expense ratio")
        assert result.status == "proceed"
        assert result.scheme_match.scheme_identifier == "nippon-nifty-500-momentum-50"

    def test_pii_aadhaar_rejected(self):
        result = process_query("my aadhaar 1234 5678 9012 ICICI Flexicap exit load")
        assert result.status == "reject"
        assert result.rejection_reason == "pii_detected"

    def test_result_has_query_class(self):
        """Every result should carry the query_class."""
        result = process_query("expense ratio of ICICI Flexicap")
        assert result.query_class is not None

    def test_result_classification_attached(self):
        """Classification result should be attached on proceed."""
        result = process_query("expense ratio of ICICI Large Cap")
        assert result.classification is not None

    def test_nippon_nifty_smallcap_proceeds(self):
        result = process_query("Nippon Smallcap 250 minimum SIP")
        assert result.status == "proceed"
        assert result.scheme_match.scheme_identifier == "nippon-nifty-smallcap-250"

    def test_icici_nifty_largemidcap_proceeds(self):
        result = process_query("ICICI LargeMidcap 250 benchmark index")
        assert result.status == "proceed"
        assert result.scheme_match.scheme_identifier == "icici-nifty-largemidcap-250"
