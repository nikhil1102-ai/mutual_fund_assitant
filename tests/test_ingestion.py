"""
test_ingestion.py — Unit tests for Phase 1: Data Ingestion Pipeline.

All tests that would make real network calls are mocked.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ── Project root on sys.path ────────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures & shared helpers
# ──────────────────────────────────────────────────────────────────────────────

# Minimal realistic HTML that mimics a Groww scheme page
_SAMPLE_HTML = """
<!DOCTYPE html>
<html>
<head><title>ICICI Prudential Flexicap Fund – Direct Plan – Groww</title></head>
<body>
  <nav>Navigation content that should be stripped</nav>
  <header>Header content that should be stripped</header>
  <main>
    <h1>ICICI Prudential Flexicap Fund</h1>
    <p>Fund Category: Flexi Cap Fund</p>
    <p>Riskometer: Very High Risk</p>
    <p>Benchmark: Nifty 500 TRI</p>
    <p>Expense Ratio: 0.82%</p>
    <p>Exit Load: 1% if redeemed within 1 year</p>
    <p>Minimum SIP: ₹100</p>
    <p>Investment Objective: The scheme seeks to generate long-term capital appreciation
       by investing in equity and equity related instruments.</p>
    <p>ELSS Lock-in Period: 3 years (applicable for ELSS funds only)</p>
    <p>Lock-in is applicable under Section 80C of the Income Tax Act.</p>
  </main>
  <footer>Footer content that should be stripped</footer>
</body>
</html>
"""

# ELSS-specific HTML so we can test elss_lockin category tagging
_ELSS_HTML = """
<!DOCTYPE html>
<html>
<head><title>Nippon India Tax Saver ELSS Fund – Groww</title></head>
<body>
  <main>
    <h1>Nippon India Tax Saver ELSS Fund</h1>
    <p>ELSS Lock-in Period: 3 years</p>
    <p>Tax deduction under Section 80C up to ₹1.5 lakh per year.</p>
    <p>Expense Ratio: 1.01%</p>
    <p>Exit Load: Nil (lock-in period applies)</p>
    <p>Minimum SIP: ₹100</p>
    <p>Riskometer: Very High Risk</p>
    <p>Benchmark: Nifty 500 TRI</p>
  </main>
</body>
</html>
"""


@pytest.fixture()
def sample_html() -> str:
    return _SAMPLE_HTML


@pytest.fixture()
def elss_html() -> str:
    return _ELSS_HTML


# ──────────────────────────────────────────────────────────────────────────────
# Test 1 — fetcher.fetch_url returns non-empty HTML for a valid URL
# ──────────────────────────────────────────────────────────────────────────────

class TestFetchUrl:
    """fetch_url returns non-empty HTML; Selenium fallback is attempted on failure."""

    def test_requests_success(self):
        """When requests.get succeeds, fetch_url returns the HTML body."""
        from src.ingestion.fetcher import fetch_url

        mock_response = MagicMock()
        mock_response.text = _SAMPLE_HTML
        mock_response.raise_for_status = MagicMock()

        with patch("requests.get", return_value=mock_response):
            html = fetch_url("https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth")

        assert isinstance(html, str)
        assert len(html) > 0
        assert "ICICI Prudential Flexicap" in html

    def test_raises_ingestion_error_when_all_fail(self):
        """IngestionError is raised when both requests and Selenium fail."""
        from src.ingestion.fetcher import IngestionError, fetch_url

        # requests.get always raises
        with patch("requests.get", side_effect=Exception("network error")):
            # Selenium also unavailable
            with patch(
                "src.ingestion.fetcher._fetch_with_selenium",
                return_value=None,
            ):
                with pytest.raises(IngestionError):
                    fetch_url("https://groww.in/mutual-funds/some-fund", retries=1)

    def test_selenium_fallback_used_when_requests_returns_empty(self):
        """When requests returns a tiny body, Selenium fallback is invoked."""
        from src.ingestion.fetcher import fetch_url

        mock_response = MagicMock()
        mock_response.text = "tiny"  # below _MIN_CONTENT_LENGTH
        mock_response.raise_for_status = MagicMock()

        with patch("requests.get", return_value=mock_response):
            with patch(
                "src.ingestion.fetcher._fetch_with_selenium",
                return_value=_SAMPLE_HTML,
            ) as mock_selenium:
                html = fetch_url("https://groww.in/mutual-funds/some-fund", retries=1)

        mock_selenium.assert_called_once()
        assert len(html) > 200


# ──────────────────────────────────────────────────────────────────────────────
# Test 2 — parser.parse_html removes nav/footer and returns body text
# ──────────────────────────────────────────────────────────────────────────────

class TestParseHtml:
    """parse_html strips noise elements and returns clean structured content."""

    def test_strips_nav_and_footer(self, sample_html, tmp_path, monkeypatch):
        """Navigation and footer content must not appear in clean_text."""
        from src.ingestion import parser

        monkeypatch.setattr(parser, "_RAW_DIR", tmp_path / "raw")
        monkeypatch.setattr(parser, "_PROCESSED_DIR", tmp_path / "processed")

        result = parser.parse_html(sample_html, "icici-flexicap")
        clean = result["clean_text"]

        assert "Navigation content that should be stripped" not in clean
        assert "Header content that should be stripped" not in clean
        assert "Footer content that should be stripped" not in clean

    def test_retains_scheme_content(self, sample_html, tmp_path, monkeypatch):
        """Key scheme facts must survive parsing."""
        from src.ingestion import parser

        monkeypatch.setattr(parser, "_RAW_DIR", tmp_path / "raw")
        monkeypatch.setattr(parser, "_PROCESSED_DIR", tmp_path / "processed")

        result = parser.parse_html(sample_html, "icici-flexicap")
        clean = result["clean_text"]

        assert "Expense Ratio" in clean or "expense ratio" in clean.lower()
        assert "Exit Load" in clean or "exit load" in clean.lower()

    def test_returns_correct_keys(self, sample_html, tmp_path, monkeypatch):
        """parse_html result must contain all expected keys."""
        from src.ingestion import parser

        monkeypatch.setattr(parser, "_RAW_DIR", tmp_path / "raw")
        monkeypatch.setattr(parser, "_PROCESSED_DIR", tmp_path / "processed")

        result = parser.parse_html(sample_html, "icici-flexicap")

        for key in ("scheme_identifier", "page_title", "clean_text",
                    "raw_html_path", "processed_txt_path"):
            assert key in result, f"Missing key: {key}"

    def test_persists_html_and_txt(self, sample_html, tmp_path, monkeypatch):
        """Raw HTML and clean text files must be written to disk."""
        from src.ingestion import parser

        monkeypatch.setattr(parser, "_RAW_DIR", tmp_path / "raw")
        monkeypatch.setattr(parser, "_PROCESSED_DIR", tmp_path / "processed")

        parser.parse_html(sample_html, "icici-flexicap")

        assert (tmp_path / "raw" / "icici-flexicap.html").exists()
        assert (tmp_path / "processed" / "icici-flexicap.txt").exists()


# ──────────────────────────────────────────────────────────────────────────────
# Test 3 — decide_chunking_strategy returns a justified ChunkingPolicy
# ──────────────────────────────────────────────────────────────────────────────

class TestDecideChunkingStrategy:
    """decide_chunking_strategy inspects corpus and returns a non-hardcoded policy."""

    @pytest.fixture()
    def sample_texts(self, sample_html, tmp_path, monkeypatch):
        """Return a list of cleaned texts by actually running parse_html."""
        from src.ingestion import parser

        monkeypatch.setattr(parser, "_RAW_DIR", tmp_path / "raw")
        monkeypatch.setattr(parser, "_PROCESSED_DIR", tmp_path / "processed")

        result = parser.parse_html(sample_html, "icici-flexicap")
        return [result["clean_text"]] * 5  # simulate 5 scheme pages

    def test_returns_chunking_policy(self, sample_texts, tmp_path, monkeypatch):
        """decide_chunking_strategy returns a ChunkingPolicy object."""
        from src.ingestion import chunking_strategy
        from src.ingestion.chunking_strategy import ChunkingPolicy

        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy.json")

        policy = chunking_strategy.decide_chunking_strategy(sample_texts)

        assert isinstance(policy, ChunkingPolicy)

    def test_policy_has_method(self, sample_texts, tmp_path, monkeypatch):
        """ChunkingPolicy must specify a valid method."""
        from src.ingestion import chunking_strategy

        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy.json")

        policy = chunking_strategy.decide_chunking_strategy(sample_texts)

        assert policy.method in ("recursive_character", "sentence_window", "section_aware")

    def test_policy_has_rationale(self, sample_texts, tmp_path, monkeypatch):
        """ChunkingPolicy rationale must be a non-empty string."""
        from src.ingestion import chunking_strategy

        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy.json")

        policy = chunking_strategy.decide_chunking_strategy(sample_texts)

        assert isinstance(policy.rationale, str)
        assert len(policy.rationale) > 20, "Rationale must be descriptive"

    def test_policy_has_corpus_stats(self, sample_texts, tmp_path, monkeypatch):
        """ChunkingPolicy must embed corpus_stats used to drive the decision."""
        from src.ingestion import chunking_strategy

        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy.json")

        policy = chunking_strategy.decide_chunking_strategy(sample_texts)

        assert isinstance(policy.corpus_stats, dict)
        assert "num_documents" in policy.corpus_stats

    def test_policy_persisted_to_disk(self, sample_texts, tmp_path, monkeypatch):
        """chunking_policy.json must be written to data/processed/."""
        from src.ingestion import chunking_strategy

        policy_path = tmp_path / "processed" / "chunking_policy.json"
        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH", policy_path)

        chunking_strategy.decide_chunking_strategy(sample_texts)

        assert policy_path.exists(), "chunking_policy.json was not created"
        data = json.loads(policy_path.read_text())
        assert "method" in data
        assert "rationale" in data

    def test_raises_on_empty_input(self, tmp_path, monkeypatch):
        """decide_chunking_strategy must raise ValueError for empty input."""
        from src.ingestion import chunking_strategy

        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy.json")

        with pytest.raises(ValueError, match="processed_texts must not be empty"):
            chunking_strategy.decide_chunking_strategy([])

    def test_parameters_derived_from_corpus_not_hardcoded(self, tmp_path, monkeypatch):
        """
        Different corpus characteristics should produce different chunk sizes.
        This verifies that parameters are derived dynamically, not hardcoded.
        """
        from src.ingestion import chunking_strategy

        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy.json")

        # Short corpus — all pages under 500 chars
        short_texts = ["Expense Ratio: 0.5%. Exit Load: 1%."] * 10
        short_policy = chunking_strategy.decide_chunking_strategy(short_texts)

        monkeypatch.setattr(chunking_strategy, "_POLICY_PATH",
                            tmp_path / "processed" / "chunking_policy2.json")

        # Long corpus — pages with many prose paragraphs
        long_text = " ".join(
            [f"This is a long paragraph number {i} with substantial prose content." * 5
             for i in range(20)]
        )
        long_policy = chunking_strategy.decide_chunking_strategy([long_text] * 10)

        # At least one parameter must differ between the two policies
        assert (
            short_policy.method != long_policy.method
            or short_policy.chunk_size != long_policy.chunk_size
            or short_policy.sentences_per_chunk != long_policy.sentences_per_chunk
        ), "Policy parameters should differ for very different corpus characteristics"


# ──────────────────────────────────────────────────────────────────────────────
# Test 4 — chunker.chunk_text returns chunks consistent with the policy
# ──────────────────────────────────────────────────────────────────────────────

class TestChunkText:
    """chunk_text produces non-empty chunks consistent with the applied policy."""

    def _make_policy(self, method, chunk_size=None, chunk_overlap=None, spc=None):
        from src.ingestion.chunking_strategy import ChunkingPolicy
        return ChunkingPolicy(
            method=method,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            sentences_per_chunk=spc,
            rationale="test",
        )

    def _long_text(self, words: int = 500) -> str:
        return " ".join([f"Word{i}" for i in range(words)])

    def test_recursive_character_respects_chunk_size(self):
        """All chunks must be ≤ chunk_size characters for recursive_character."""
        from src.ingestion.chunker import chunk_text

        text = self._long_text(600)
        policy = self._make_policy("recursive_character", chunk_size=300, chunk_overlap=30)
        chunks = chunk_text(text, policy=policy)

        assert len(chunks) > 0
        # Allow slight overflow only at word boundaries (max 10% tolerance)
        for c in chunks:
            assert len(c) <= 300 * 1.1, f"Chunk too large: {len(c)} chars"

    def test_sentence_window_groups_sentences(self):
        """sentence_window method produces chunks that are groups of sentences."""
        from src.ingestion.chunker import chunk_text

        text = ". ".join([f"This is sentence number {i}" for i in range(20)]) + "."
        policy = self._make_policy("sentence_window", spc=3)
        chunks = chunk_text(text, policy=policy)

        assert len(chunks) > 0
        # Each chunk should contain at most 3 sentences
        for c in chunks:
            # Count sentence-ending punctuation
            num_sentences = c.count(". ") + (1 if c.endswith(".") else 0)
            assert num_sentences <= 3 + 1  # +1 for overlap

    def test_section_aware_splits_on_blank_lines(self):
        """section_aware method must split on blank-line section boundaries."""
        from src.ingestion.chunker import chunk_text

        text = (
            "Expense Ratio\nExpense Ratio: 0.82%\n\n"
            "Exit Load\nExit Load: 1% if redeemed within 1 year.\n\n"
            "Minimum Investment\nMinimum SIP: ₹100. Minimum Lump Sum: ₹1000.\n\n"
            "Investment Objective\nThe scheme seeks long-term capital appreciation.\n"
        )
        policy = self._make_policy("section_aware", chunk_size=400, chunk_overlap=40)
        chunks = chunk_text(text, policy=policy)

        assert len(chunks) >= 2, "Should produce at least as many chunks as sections"

    def test_raises_on_empty_text(self):
        """chunk_text must raise ValueError for empty/whitespace input."""
        from src.ingestion.chunker import chunk_text

        policy = self._make_policy("recursive_character", chunk_size=300, chunk_overlap=30)
        with pytest.raises(ValueError, match="empty or whitespace"):
            chunk_text("   ", policy=policy)

    def test_all_chunks_non_empty(self):
        """No chunk should be an empty or whitespace-only string."""
        from src.ingestion.chunker import chunk_text

        text = self._long_text(300)
        policy = self._make_policy("recursive_character", chunk_size=200, chunk_overlap=20)
        chunks = chunk_text(text, policy=policy)

        for i, c in enumerate(chunks):
            assert c.strip(), f"Chunk {i} is empty or whitespace-only"


# ──────────────────────────────────────────────────────────────────────────────
# Test 5 — metadata.tag_metadata produces all required fields with correct types
# ──────────────────────────────────────────────────────────────────────────────

class TestTagMetadata:
    """tag_metadata produces all 10 metadata fields with correct types."""

    _REQUIRED_FIELDS = [
        "chunk_id", "amc_name", "scheme_name", "scheme_identifier",
        "faq_category", "source_url", "source_title", "document_type",
        "ingestion_date", "content_hash",
    ]

    def _make_doc(self, text: str = "Expense Ratio: 0.82%"):
        from src.ingestion.metadata import tag_metadata
        return tag_metadata(
            chunk_text=text,
            scheme_identifier="icici-flexicap",
            amc_name="ICICI Prudential Mutual Fund",
            scheme_name="ICICI Prudential Flexicap Fund – Direct Growth",
            source_url="https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
            source_title="ICICI Prudential Flexicap Fund – Groww",
        )

    def test_all_required_fields_present(self):
        """All 10 metadata fields must be present in the ChunkDocument."""
        doc = self._make_doc()
        for field in self._required_fields:
            assert hasattr(doc, field), f"Missing metadata field: {field}"

    # workaround: bind _REQUIRED_FIELDS as instance attr for parametrize
    _required_fields = _REQUIRED_FIELDS

    def test_chunk_id_is_uuid(self):
        """chunk_id must be a valid UUID v4 string."""
        import re
        doc = self._make_doc()
        uuid_pattern = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
        assert re.match(uuid_pattern, doc.chunk_id, re.IGNORECASE), (
            f"chunk_id is not a valid UUID v4: {doc.chunk_id}"
        )

    def test_content_hash_is_sha256(self):
        """content_hash must be a 64-character hex SHA-256 digest."""
        doc = self._make_doc()
        assert isinstance(doc.content_hash, str)
        assert len(doc.content_hash) == 64
        assert all(c in "0123456789abcdef" for c in doc.content_hash)

    def test_document_type_is_scheme_page(self):
        """document_type must always be 'scheme_page'."""
        doc = self._make_doc()
        assert doc.document_type == "scheme_page"

    def test_ingestion_date_format(self):
        """ingestion_date must be ISO-8601 YYYY-MM-DD format."""
        import re
        doc = self._make_doc()
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", doc.ingestion_date), (
            f"ingestion_date has unexpected format: {doc.ingestion_date}"
        )

    def test_scheme_identifier_preserved(self):
        """scheme_identifier must match the value passed to tag_metadata."""
        doc = self._make_doc()
        assert doc.scheme_identifier == "icici-flexicap"

    def test_text_field_present(self):
        """ChunkDocument must include the original text field."""
        doc = self._make_doc("Expense Ratio: 0.82%")
        assert doc.text == "Expense Ratio: 0.82%"

    def test_unique_chunk_ids(self):
        """Two calls to tag_metadata with the same text must produce different chunk_ids."""
        doc1 = self._make_doc()
        doc2 = self._make_doc()
        assert doc1.chunk_id != doc2.chunk_id


# ──────────────────────────────────────────────────────────────────────────────
# Test 6 — ELSS chunk gets faq_category = "elss_lockin"
# ──────────────────────────────────────────────────────────────────────────────

class TestElssCategory:
    """ELSS-related chunks must be tagged with faq_category = 'elss_lockin'."""

    def test_elss_keyword_triggers_lockin_category(self):
        """'elss' keyword in chunk text → faq_category = 'elss_lockin'."""
        from src.ingestion.metadata import tag_metadata

        doc = tag_metadata(
            chunk_text="ELSS Lock-in Period: 3 years under Section 80C.",
            scheme_identifier="nippon-tax-saver-elss",
            amc_name="Nippon India Mutual Fund",
            scheme_name="Nippon India Tax Saver ELSS Fund – Direct Growth",
            source_url="https://groww.in/mutual-funds/nippon-india-elss-tax-saver-fund-direct-growth",
            source_title="Nippon India Tax Saver ELSS Fund – Groww",
        )
        assert doc.faq_category == "elss_lockin", (
            f"Expected 'elss_lockin', got '{doc.faq_category}'"
        )

    def test_80c_keyword_triggers_lockin_category(self):
        """'80C' keyword → faq_category = 'elss_lockin'."""
        from src.ingestion.metadata import tag_metadata

        doc = tag_metadata(
            chunk_text="Tax saving under 80C with a mandatory 3-year lock-in.",
            scheme_identifier="nippon-tax-saver-elss",
            amc_name="Nippon India Mutual Fund",
            scheme_name="Nippon India Tax Saver ELSS Fund – Direct Growth",
            source_url="https://groww.in/mutual-funds/nippon-india-elss-tax-saver-fund-direct-growth",
            source_title="Nippon India Tax Saver ELSS Fund – Groww",
        )
        assert doc.faq_category == "elss_lockin"

    def test_elss_page_produces_at_least_one_elss_lockin_chunk(
        self, tmp_path, monkeypatch
    ):
        """
        Full parse → chunk → tag pipeline for the ELSS page must produce
        at least one chunk tagged 'elss_lockin'.
        """
        from src.ingestion import parser, chunking_strategy, chunker
        from src.ingestion.metadata import tag_all_chunks

        monkeypatch.setattr(parser, "_RAW_DIR", tmp_path / "raw")
        monkeypatch.setattr(parser, "_PROCESSED_DIR", tmp_path / "processed")
        monkeypatch.setattr(
            chunking_strategy, "_POLICY_PATH",
            tmp_path / "processed" / "chunking_policy.json",
        )
        monkeypatch.setattr(chunking_strategy, "_PROCESSED_DIR", tmp_path / "processed")

        parse_result = parser.parse_html(_ELSS_HTML, "nippon-tax-saver-elss")
        clean_text = parse_result["clean_text"]

        policy = chunking_strategy.decide_chunking_strategy([clean_text])
        chunks = chunker.chunk_text(clean_text, policy=policy)

        docs = tag_all_chunks(
            chunks=chunks,
            scheme_identifier="nippon-tax-saver-elss",
            amc_name="Nippon India Mutual Fund",
            scheme_name="Nippon India Tax Saver ELSS Fund – Direct Growth",
            source_url="https://groww.in/mutual-funds/nippon-india-elss-tax-saver-fund-direct-growth",
            source_title="Nippon India Tax Saver ELSS Fund – Groww",
        )

        elss_chunks = [d for d in docs if d.faq_category == "elss_lockin"]
        assert len(elss_chunks) >= 1, (
            f"Expected at least 1 chunk tagged 'elss_lockin', got 0. "
            f"All categories: {[d.faq_category for d in docs]}"
        )

    def test_other_categories_not_elss(self):
        """Non-ELSS text must not get the elss_lockin category."""
        from src.ingestion.metadata import tag_metadata

        doc = tag_metadata(
            chunk_text="Expense Ratio: 0.82% per annum.",
            scheme_identifier="icici-flexicap",
            amc_name="ICICI Prudential Mutual Fund",
            scheme_name="ICICI Prudential Flexicap Fund – Direct Growth",
            source_url="https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
            source_title="ICICI Prudential Flexicap Fund – Groww",
        )
        assert doc.faq_category == "expense_ratio"
        assert doc.faq_category != "elss_lockin"


# ──────────────────────────────────────────────────────────────────────────────
# Test 7 — FAQ category auto-tagging covers all defined categories
# ──────────────────────────────────────────────────────────────────────────────

class TestFaqCategoryTagging:
    """Verify that each FAQ category is correctly triggered by its keywords."""

    @pytest.mark.parametrize("text,expected_category", [
        ("The expense ratio of this fund is 0.82% (TER).", "expense_ratio"),
        ("Exit load: 1% if redeemed within 12 months.", "exit_load"),
        ("Minimum SIP investment is ₹100 per month.", "minimum_investment"),
        ("ELSS lock-in period is 3 years under 80C.", "elss_lockin"),
        ("Riskometer: Very High Risk.", "riskometer"),
        ("Benchmark: Nifty 500 TRI index.", "benchmark"),
        ("The investment objective of the scheme is growth.", "scheme_objective"),
        ("Download capital gains statement from CAMS.", "statement_download"),
        ("Some random text with no matching keyword.", "general"),
    ])
    def test_category_tagging(self, text: str, expected_category: str):
        """Each keyword set must map to the correct faq_category."""
        from src.ingestion.metadata import tag_metadata

        doc = tag_metadata(
            chunk_text=text,
            scheme_identifier="icici-flexicap",
            amc_name="ICICI Prudential Mutual Fund",
            scheme_name="ICICI Prudential Flexicap Fund – Direct Growth",
            source_url="https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
            source_title="ICICI Prudential Flexicap Fund – Groww",
        )
        assert doc.faq_category == expected_category, (
            f"Text: {text!r}\nExpected: {expected_category!r}, Got: {doc.faq_category!r}"
        )
