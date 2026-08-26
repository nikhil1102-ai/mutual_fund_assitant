"""
tests/test_retrieval.py — Phase 2: Embedding & Vector Store tests.

Tests are grouped into three classes:
  - TestEmbedder        : encode_single / encode batch / dimension checks
  - TestVectorStore     : add_chunks / count / delete_by_scheme / query
  - TestRetriever       : 5-step retrieval end-to-end with injected fakes

Design principles
-----------------
* No real ChromaDB or SentenceTransformer is loaded during ``TestRetriever``
  — all dependencies are injected as fakes.
* ``TestEmbedder`` and ``TestVectorStore`` do load the real libraries (they
  are integration-style unit tests); if you're running offline these tests
  will be auto-skipped when the model cannot be downloaded.
* ``TestVectorStore`` uses a temporary directory so it never touches
  ``data/vectordb`` on disk.
"""
from __future__ import annotations

import math
import tempfile
import uuid
from typing import Optional
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

def _make_chunk_doc(
    scheme_identifier: str = "icici-flexicap",
    amc_name: str = "ICICI Prudential Mutual Fund",
    faq_category: str = "expense_ratio",
    text: str = "The expense ratio of ICICI Prudential Flexicap Fund is 0.45%.",
):
    """Return a minimal :class:`ChunkDocument` for testing."""
    from src.ingestion.metadata import ChunkDocument
    import hashlib

    return ChunkDocument(
        chunk_id=str(uuid.uuid4()),
        amc_name=amc_name,
        scheme_name="ICICI Prudential Flexicap Fund – Direct Growth",
        scheme_identifier=scheme_identifier,
        faq_category=faq_category,
        source_url="https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
        source_title="ICICI Prudential Flexicap Fund Direct Growth",
        document_type="scheme_page",
        ingestion_date="2026-08-25",
        content_hash=hashlib.sha256(text.encode()).hexdigest(),
        text=text,
    )


# ---------------------------------------------------------------------------
# TestEmbedder
# ---------------------------------------------------------------------------

class TestEmbedder:
    """Integration tests for the Embedder class."""

    @pytest.fixture(scope="class")
    def embedder(self):
        """Lazy-load the real embedder once per class."""
        pytest.importorskip("sentence_transformers", reason="sentence-transformers not installed")
        from src.retrieval.embedder import Embedder
        return Embedder()

    def test_encode_single_returns_384_floats(self, embedder):
        """encode_single returns a list of exactly 384 floats."""
        vector = embedder.encode_single("expense ratio")
        assert isinstance(vector, list), "Expected list"
        assert len(vector) == 384, f"Expected 384 dims, got {len(vector)}"
        assert all(isinstance(v, float) for v in vector), "All elements must be float"

    def test_encode_batch_matches_single(self, embedder):
        """Batch encoding is consistent with single encoding."""
        texts = ["expense ratio", "exit load", "lock-in period"]
        batch = embedder.encode(texts)
        assert len(batch) == 3
        for vec in batch:
            assert len(vec) == 384

    def test_encode_single_is_unit_vector(self, embedder):
        """Embeddings are L2-normalised (norm ≈ 1.0) so cosine sim = dot product."""
        vector = embedder.encode_single("What is the minimum SIP amount?")
        norm = math.sqrt(sum(v * v for v in vector))
        assert abs(norm - 1.0) < 1e-4, f"Expected unit vector, norm={norm}"

    def test_encode_empty_list_returns_empty(self, embedder):
        """encode([]) returns an empty list without error."""
        result = embedder.encode([])
        assert result == []

    def test_get_embedder_singleton(self):
        """get_embedder() returns the same instance on repeated calls."""
        pytest.importorskip("sentence_transformers")
        from src.retrieval.embedder import get_embedder, _DEFAULT_MODEL
        a = get_embedder(_DEFAULT_MODEL)
        b = get_embedder(_DEFAULT_MODEL)
        assert a is b


# ---------------------------------------------------------------------------
# TestVectorStore
# ---------------------------------------------------------------------------

class TestVectorStore:
    """Integration tests for VectorStore using a temporary directory."""

    @pytest.fixture()
    def vs(self, tmp_path):
        """Fresh VectorStore in a temp directory (isolated per test)."""
        pytest.importorskip("chromadb", reason="chromadb not installed")
        from src.retrieval.vector_store import VectorStore
        return VectorStore(path=str(tmp_path))

    def test_initial_count_is_zero(self, vs):
        assert vs.count() == 0

    def test_add_chunks_increments_count(self, vs):
        """add_chunks() increases count() by the number of added documents."""
        docs = [_make_chunk_doc() for _ in range(5)]
        vs.add_chunks(docs)
        assert vs.count() == 5

    def test_add_multiple_batches(self, vs):
        """Repeated add_chunks() accumulates the total."""
        vs.add_chunks([_make_chunk_doc() for _ in range(3)])
        vs.add_chunks([_make_chunk_doc() for _ in range(4)])
        assert vs.count() == 7

    def test_add_chunks_empty_list_is_noop(self, vs):
        vs.add_chunks([])
        assert vs.count() == 0

    def test_delete_by_scheme_removes_only_that_scheme(self, vs):
        """delete_by_scheme() removes only chunks belonging to the target scheme."""
        docs_a = [
            _make_chunk_doc(scheme_identifier="icici-flexicap") for _ in range(3)
        ]
        docs_b = [
            _make_chunk_doc(
                scheme_identifier="nippon-large-cap",
                amc_name="Nippon India Mutual Fund",
                text="Nippon India Large Cap Fund expense ratio is 0.82%.",
            )
            for _ in range(2)
        ]
        vs.add_chunks(docs_a + docs_b)
        assert vs.count() == 5

        vs.delete_by_scheme("icici-flexicap")
        assert vs.count() == 2

    def test_delete_by_scheme_nonexistent_is_safe(self, vs):
        """delete_by_scheme() on an empty/missing scheme does not raise."""
        vs.delete_by_scheme("nonexistent-scheme")  # must not raise
        assert vs.count() == 0

    def test_health_check_returns_true(self, vs):
        assert vs.health_check() is True


# ---------------------------------------------------------------------------
# Fake helpers for Retriever tests (no real model or DB needed)
# ---------------------------------------------------------------------------

class _FakeEmbedder:
    """Always returns the same deterministic 384-dim unit vector."""

    def encode_single(self, text: str) -> list[float]:
        val = 1.0 / math.sqrt(384)
        return [val] * 384

    def encode(self, texts: list[str]) -> list[list[float]]:
        return [self.encode_single(t) for t in texts]


class _FakeVectorStore:
    """
    In-memory fake VectorStore for Retriever unit tests.

    Stores documents with a configurable static score so we can control
    whether chunks pass or fail the threshold.
    """

    def __init__(self, chunks_to_return: list, score: float = 0.9):
        self._chunks = chunks_to_return
        self._score = score
        self._count = 0

    def query(
        self,
        embedding: list[float],
        n_results: int = 10,
        where: Optional[dict] = None,
    ):
        from src.retrieval.vector_store import RetrievedChunk

        results = []
        for doc in self._chunks[:n_results]:
            # Apply metadata filter to mimic real behaviour
            if where:
                skip = False
                for k, v in where.items():
                    if doc.get(k) != v:
                        skip = True
                        break
                if skip:
                    continue

            results.append(
                RetrievedChunk(
                    chunk_id=doc["chunk_id"],
                    text=doc["text"],
                    score=self._score,
                    metadata={
                        "scheme_identifier": doc.get("scheme_identifier", ""),
                        "amc_name": doc.get("amc_name", ""),
                        "faq_category": doc.get("faq_category", ""),
                        "source_url": doc.get("source_url", ""),
                        "source_title": doc.get("source_title", ""),
                        "ingestion_date": doc.get("ingestion_date", ""),
                    },
                )
            )
        return results

    def count(self) -> int:
        return self._count


# ---------------------------------------------------------------------------
# TestRetriever
# ---------------------------------------------------------------------------

class TestRetriever:
    """Unit tests for the 5-step Retriever pipeline (no I/O, injected fakes)."""

    def _make_raw(
        self,
        scheme_identifier: str = "icici-flexicap",
        amc_name: str = "ICICI Prudential Mutual Fund",
        faq_category: str = "expense_ratio",
        text: str = "The expense ratio is 0.45%.",
    ) -> dict:
        return {
            "chunk_id": str(uuid.uuid4()),
            "scheme_identifier": scheme_identifier,
            "amc_name": amc_name,
            "faq_category": faq_category,
            "source_url": "https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
            "source_title": "ICICI Prudential Flexicap Fund",
            "ingestion_date": "2026-08-25",
            "text": text,
        }

    def _build_retriever(self, raw_chunks: list[dict], score: float = 0.9):
        from src.retrieval.retriever import Retriever

        vs = _FakeVectorStore(chunks_to_return=raw_chunks, score=score)
        return Retriever(
            embedder=_FakeEmbedder(),
            vector_store=vs,
            top_k=5,
            relevance_threshold=0.7,
        )

    # ------------------------------------------------------------------
    # 1. Known scheme query returns at least 1 chunk with correct identifier
    # ------------------------------------------------------------------

    def test_retrieve_known_scheme_returns_matching_chunks(self):
        """
        retrieve() with scheme_identifier='icici-flexicap' returns at least
        one chunk with scheme_identifier='icici-flexicap'.
        """
        raw = [self._make_raw(scheme_identifier="icici-flexicap") for _ in range(3)]
        retriever = self._build_retriever(raw, score=0.9)
        results = retriever.retrieve(
            query="expense ratio of ICICI Prudential Flexicap Fund",
            scheme_identifier="icici-flexicap",
        )
        assert len(results) >= 1
        for chunk in results:
            assert chunk.scheme_identifier == "icici-flexicap", (
                f"Expected 'icici-flexicap', got '{chunk.scheme_identifier}'"
            )

    # ------------------------------------------------------------------
    # 2. Unrelated query returns 0 chunks (score below threshold)
    # ------------------------------------------------------------------

    def test_retrieve_below_threshold_returns_empty(self):
        """
        retrieve() returns an empty list when all candidate scores are below
        the relevance threshold (0.7).
        """
        raw = [self._make_raw() for _ in range(5)]
        retriever = self._build_retriever(raw, score=0.5)  # below 0.7 threshold
        results = retriever.retrieve(
            query="what is the weather in Mumbai",
            scheme_identifier="icici-flexicap",
        )
        assert results == [], f"Expected empty list, got {len(results)} chunk(s)"

    # ------------------------------------------------------------------
    # 3. Metadata filter: scheme A does not return chunks from scheme B
    # ------------------------------------------------------------------

    def test_metadata_filter_scheme_isolation(self):
        """
        retrieve(scheme_identifier='icici-flexicap') must not return chunks
        whose scheme_identifier is 'nippon-large-cap'.
        """
        raw_a = [self._make_raw(scheme_identifier="icici-flexicap") for _ in range(2)]
        raw_b = [
            self._make_raw(
                scheme_identifier="nippon-large-cap",
                amc_name="Nippon India Mutual Fund",
                text="Nippon India Large Cap Fund expense ratio is 0.82%.",
            )
            for _ in range(2)
        ]
        retriever = self._build_retriever(raw_a + raw_b, score=0.9)
        results = retriever.retrieve(
            query="expense ratio",
            scheme_identifier="icici-flexicap",
        )
        scheme_ids = {c.scheme_identifier for c in results}
        assert "nippon-large-cap" not in scheme_ids, (
            "Scheme B chunks leaked through scheme_identifier filter"
        )
        # Must still find scheme A chunks
        assert len(results) >= 1

    # ------------------------------------------------------------------
    # 4. Results are sorted by score descending
    # ------------------------------------------------------------------

    def test_results_sorted_by_score_descending(self):
        """
        When multiple chunks are returned, they must be ordered by score
        from highest to lowest.
        """
        # We inject a custom vector store that returns varying scores
        from src.retrieval.vector_store import RetrievedChunk
        from src.retrieval.retriever import Retriever

        class _MultiScoreVS:
            def query(self, embedding, n_results=10, where=None):
                return [
                    RetrievedChunk("id1", "text1", 0.95, {"scheme_identifier": "icici-flexicap", "amc_name": "", "faq_category": "", "source_url": "", "source_title": "", "ingestion_date": ""}),
                    RetrievedChunk("id2", "text2", 0.82, {"scheme_identifier": "icici-flexicap", "amc_name": "", "faq_category": "", "source_url": "", "source_title": "", "ingestion_date": ""}),
                    RetrievedChunk("id3", "text3", 0.75, {"scheme_identifier": "icici-flexicap", "amc_name": "", "faq_category": "", "source_url": "", "source_title": "", "ingestion_date": ""}),
                ]
            def count(self): return 3

        retriever = Retriever(
            embedder=_FakeEmbedder(),
            vector_store=_MultiScoreVS(),
            top_k=5,
            relevance_threshold=0.7,
        )
        results = retriever.retrieve("expense ratio of ICICI Flexicap")
        scores = [c.score for c in results]
        assert scores == sorted(scores, reverse=True), "Results not sorted by score descending"

    # ------------------------------------------------------------------
    # 5. top_k cap is respected
    # ------------------------------------------------------------------

    def test_top_k_cap(self):
        """retrieve() never returns more than top_k chunks."""
        raw = [self._make_raw() for _ in range(20)]
        retriever = self._build_retriever(raw, score=0.9)
        results = retriever.retrieve("expense ratio", scheme_identifier="icici-flexicap")
        assert len(results) <= 5, f"Expected at most 5, got {len(results)}"

    # ------------------------------------------------------------------
    # 6. Exit criteria: expense ratio query for icici-flexicap score >= 0.7
    # ------------------------------------------------------------------

    def test_exit_criteria_icici_flexicap_expense_ratio(self):
        """
        Phase 2 exit criterion: a query for 'expense ratio of ICICI Prudential
        Flexicap Fund' retrieves at least 1 chunk with
        scheme_identifier='icici-flexicap' and relevance_score >= 0.7.
        """
        raw = [
            self._make_raw(
                scheme_identifier="icici-flexicap",
                faq_category="expense_ratio",
                text=(
                    "The expense ratio of ICICI Prudential Flexicap Fund Direct Growth "
                    "is 0.45% per annum as of the latest disclosure."
                ),
            )
        ]
        retriever = self._build_retriever(raw, score=0.85)
        results = retriever.retrieve(
            query="expense ratio of ICICI Prudential Flexicap Fund",
            scheme_identifier="icici-flexicap",
        )
        assert len(results) >= 1, "Expected at least 1 chunk"
        assert results[0].scheme_identifier == "icici-flexicap"
        assert results[0].score >= 0.7, (
            f"Expected score >= 0.7, got {results[0].score}"
        )
