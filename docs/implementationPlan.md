# Implementation Plan – RAG-Based Mutual Fund FAQ Assistant

> **Derived from:** [architecture.md](file:///d:/nextleap/RAG-Mutual_Fund/docs/architecture.md) · [problemStatement.md](file:///d:/nextleap/RAG-Mutual_Fund/docs/problemStatement.md)
> **Date:** 26-Aug-2026 · **Status:** Active

---

## Overview

| Phase | Title | Key Deliverable | Depends On |
|-------|-------|----------------|------------|
| 0 | Project Scaffold | Working repo skeleton + smoke tests | — |
| 1 | Data Ingestion Pipeline | 10 Groww pages scraped → ChromaDB populated | 0 |
| 2 | Embedding & Vector Store | Retriever returning ranked chunks | 1 |
| 3 | Query Processing Pipeline | 6-stage guard validating all query types | 2 |
| 4 | LLM Generation Layer | Groq returning grounded 3-sentence answers | 2, 3 |
| 5 | Guardrail & Validation Layer | 7 validators enforcing all safety rules | 3, 4 |
| 6 | API & Response Layer | 4 FastAPI endpoints with full JSON contracts | 3, 4, 5 |
| 7 | UI Layer | Complete chat UI from Stitch designs | 6 |
| 8 | Integration Testing | All 7 scenario tests passing | 6, 7 |
| 9 | Hardening & Deployment | Docker, README, rate-limiting, production-ready | 8 |

---

## Phase 0 — Project Scaffold

**Goal:** Establish the full project skeleton so that every subsequent phase has a verified home for its code.

**Exit Criteria:** `pytest tests/test_scaffold.py -v` passes all smoke tests with zero errors.

### Files to Create

```
RAG-Mutual_Fund/
├── src/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app entry point (stub)
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py          # pydantic-settings BaseSettings
│   │   ├── schemes.py           # 10 scheme definitions + alias map + Groww URLs
│   │   └── sources.py           # Source allowlist (groww.in pattern)
│   ├── ingestion/               # Empty __init__.py only
│   ├── query/                   # Empty __init__.py only
│   ├── retrieval/               # Empty __init__.py only
│   ├── generation/              # Empty __init__.py only
│   ├── guardrails/              # Empty __init__.py only
│   ├── response/                # Empty __init__.py only
│   └── api/
│       ├── __init__.py
│       └── routes.py            # Stub: 4 endpoints returning 501
├── ui/
│   ├── index.html               # Placeholder shell
│   ├── states.html              # Placeholder
│   ├── mobile.html              # Placeholder
│   └── assets/
│       ├── app.js               # Placeholder
│       └── overrides.css        # Placeholder
├── data/
│   ├── raw/.gitkeep
│   ├── processed/.gitkeep
│   └── vectordb/.gitkeep
├── tests/
│   ├── conftest.py
│   └── test_scaffold.py
├── scripts/
│   └── ingest.py               # CLI stub
├── requirements.txt
├── .env.example
└── .gitignore
```

### `src/config/schemes.py` — 10 Scheme Registry

Define all 10 schemes with:
- Full canonical name
- AMC name
- Identifier slug
- Groww URL
- Alias list (for scheme identification in Phase 3)

### `src/config/settings.py` — Environment Config

```python
class Settings(BaseSettings):
    groq_api_key: str
    llm_model: str = "llama-3.3-70b-versatile"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    vector_db_path: str = "./data/vectordb"
    vector_db_top_k: int = 5
    relevance_threshold: float = 0.7
    chunk_size: int = 500
    chunk_overlap: int = 50
    api_rate_limit: int = 60

    model_config = SettingsConfigDict(env_file=".env")
```

### Smoke Tests (`tests/test_scaffold.py`)

- All `src/` sub-packages importable
- All 10 schemes present in `schemes.py` with correct identifiers
- All 10 Groww URLs are non-empty strings
- `Settings` loads without error from `.env.example`
- `data/raw/`, `data/processed/`, `data/vectordb/` directories exist

### `.env.example`

```env
GROQ_API_KEY=your-groq-api-key-here
LLM_MODEL=llama-3.3-70b-versatile
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
VECTOR_DB_PATH=./data/vectordb
VECTOR_DB_TOP_K=5
RELEVANCE_THRESHOLD=0.7
CHUNK_SIZE=500
CHUNK_OVERLAP=50
API_RATE_LIMIT=60
```

---

## Phase 1 — Data Ingestion Pipeline

**Goal:** Scrape all 10 Groww scheme pages, parse the content into clean text, chunk it, tag every chunk with metadata, and persist to `data/raw/` and `data/processed/`.

**Exit Criteria:** Running `python scripts/ingest.py --dry-run` successfully fetches, parses, and chunks all 10 pages. 10 JSON files exist in `data/processed/` with correct metadata, and `data/processed/chunking_policy.json` exists, recording the chunking policy decided after reviewing the normalized corpus.

### Files to Create

| File | Responsibility |
|------|---------------|
| `src/ingestion/fetcher.py` | HTTP GET with retries; Selenium fallback for JS-rendered pages |
| `src/ingestion/parser.py` | BeautifulSoup4 — extract scheme-specific text, strip nav/ads/footer |
| `src/ingestion/chunking_strategy.py` | Reviews the normalized corpus (post-parsing) and decides the chunking policy — see dedicated section below |
| `src/ingestion/chunker.py` | Applies the chunking policy decided by `chunking_strategy.py` (no chunk size/overlap/method is pre-decided) |
| `src/ingestion/metadata.py` | Tag each chunk with the full metadata schema |
| `src/ingestion/pipeline.py` | Orchestrate: fetch → parse (normalize) → **decide chunking strategy** → chunk → tag → save |
| `scripts/ingest.py` | CLI: `--dry-run`, `--scheme <id>`, `--all`, `--force-refresh` |

### `src/ingestion/fetcher.py`

```python
def fetch_url(url: str, retries: int = 3) -> str:
    """
    Attempt plain requests.get first.
    On failure or empty body, fall back to Selenium headless Chrome.
    Raises IngestionError after all retries are exhausted.
    """
```

Retry policy: exponential backoff — 2s, 4s, 8s between attempts.

### `src/ingestion/parser.py`

Target content regions on Groww scheme pages:
- Fund name, category, risk, benchmark
- Expense ratio, exit load, minimum investment / SIP
- Scheme objective, key facts
- ELSS-specific: lock-in period

Remove: navigation, hero banners, related funds sections, disclaimers, cookie notices.

Save cleaned plain text to `data/raw/<scheme-identifier>.html` (original) and `data/processed/<scheme-identifier>.txt` (cleaned).

### `src/ingestion/chunking_strategy.py` — Chunking Strategy Decision (Post-Normalization)

**Chunking strategy is not pre-decided.** Once all 10 scheme pages have been fetched, parsed, and normalized into clean text (`data/processed/*.txt`), this step reviews the actual normalized corpus and decides the chunking policy to apply — before any chunking happens.

```python
def decide_chunking_strategy(processed_texts: list[str]) -> ChunkingPolicy:
    """
    Reviews the normalized corpus (data/processed/*.txt) and determines:
      - chunking method (e.g. fixed-size recursive character split,
        semantic/section-aware split, sentence-window, etc.)
      - chunk size and overlap (if a size-based method is chosen)
      - whether different content regions (e.g. tabular fund facts vs.
        prose scheme objective) warrant different sub-strategies

    Basis for the decision: observed document length, structural
    consistency across the 10 pages (headings/sections vs. flat text),
    density of short fact-like fields (expense ratio, exit load, etc.)
    vs. longer prose, and any duplication/boilerplate patterns found.

    Returns a ChunkingPolicy object consumed by chunker.py.
    Persists the chosen policy + rationale to
    data/processed/chunking_policy.json for traceability.
    """
```

**Output artifact:** `data/processed/chunking_policy.json` — records the chosen method, parameters, and the rationale derived from reviewing the normalized data. `chunker.py` reads this artifact rather than using any hard-coded chunk size/overlap.

### `src/ingestion/metadata.py` — Chunk Metadata Schema

Every chunk must carry:

| Field | Source |
|-------|--------|
| `chunk_id` | UUID v4 |
| `amc_name` | From `schemes.py` registry |
| `scheme_name` | From `schemes.py` registry |
| `scheme_identifier` | From `schemes.py` registry |
| `faq_category` | Auto-tagged by keyword heuristic (see below) |
| `source_url` | Groww URL from `schemes.py` |
| `source_title` | Parsed `<title>` from fetched page |
| `document_type` | `"scheme_page"` |
| `ingestion_date` | `datetime.utcnow().date().isoformat()` |
| `content_hash` | `hashlib.sha256(chunk_text.encode()).hexdigest()` |

**FAQ category auto-tagging** (keyword heuristics applied to chunk text):

| Category | Trigger Keywords |
|----------|-----------------|
| `expense_ratio` | expense ratio, TER, total expense |
| `exit_load` | exit load, redemption charge |
| `minimum_investment` | minimum SIP, minimum investment, min lump |
| `elss_lockin` | lock-in, ELSS, 80C, tax saver |
| `riskometer` | riskometer, risk level, very high risk, high risk |
| `benchmark` | benchmark, index, Nifty, BSE |
| `scheme_objective` | investment objective, scheme objective, fund objective |
| `statement_download` | statement, capital gains, account statement, CAMS, KFintech |
| `general` | fallback if no category matched |

### `scripts/ingest.py` CLI

```bash
python scripts/ingest.py --all                    # ingest all 10 schemes
python scripts/ingest.py --scheme icici-flexicap  # ingest one scheme
python scripts/ingest.py --dry-run                # fetch + parse only, do NOT write to vectordb
python scripts/ingest.py --force-refresh          # re-ingest even if today's data exists
```

### Tests (`tests/test_ingestion.py`)

- `fetch_url` returns non-empty string for a valid Groww URL
- `parse_html` removes nav elements and returns body text
- `decide_chunking_strategy` runs only after normalization and returns a `ChunkingPolicy` with a method and parameters justified by the reviewed corpus (not a hard-coded default)
- `chunk_text` returns chunks consistent with the policy produced by `decide_chunking_strategy` (size/overlap bounds if size-based, section boundaries if structure-based)
- `tag_metadata` produces all required metadata fields with correct types
- Chunk for ELSS scheme page gets `faq_category = "elss_lockin"` at least once

---

## Phase 2 — Embedding & Vector Store

**Goal:** Embed chunked documents and store them in ChromaDB. Implement a retriever that returns the top-K relevant chunks for a given query, filtered by AMC and scheme.

**Exit Criteria:** A test query for "expense ratio of ICICI Prudential Flexicap Fund" retrieves at least 1 chunk with `scheme_identifier = "icici-flexicap"` and `relevance_score >= 0.7`.

### Files to Create

| File | Responsibility |
|------|---------------|
| `src/retrieval/embedder.py` | Wrap `sentence-transformers/all-MiniLM-L6-v2` — encode texts to 384-dim vectors |
| `src/retrieval/vector_store.py` | ChromaDB wrapper — `add_chunks()`, `query()`, `delete_by_scheme()`, `count()` |
| `src/retrieval/retriever.py` | 5-step retrieval: embed → search → metadata filter → threshold → return |

### `src/retrieval/embedder.py`

```python
class Embedder:
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)

    def encode(self, texts: list[str]) -> list[list[float]]:
        """Returns list of 384-dim float vectors."""

    def encode_single(self, text: str) -> list[float]:
        """Convenience wrapper for a single text."""
```

### `src/retrieval/vector_store.py`

```python
class VectorStore:
    def add_chunks(self, chunks: list[ChunkDocument]) -> None: ...
    def query(self, embedding: list[float], n_results: int, where: dict) -> list[RetrievedChunk]: ...
    def delete_by_scheme(self, scheme_identifier: str) -> None: ...
    def count(self) -> int: ...
    def health_check(self) -> bool: ...
```

ChromaDB collection name: `"mutual_fund_faq"`. Use cosine distance metric.

### `src/retrieval/retriever.py` — 5-Step Retrieval

```
Step 1: embed_query(user_query) → 384-dim vector
Step 2: vector_store.query(embedding, n_results=TOP_K * 2, where={}) → candidates
Step 3: metadata filter:
          if amc_name is known  → keep only chunks where metadata["amc_name"] == amc_name
          if scheme_identifier  → keep only chunks where metadata["scheme_identifier"] == scheme_id
          if faq_category       → prefer chunks where metadata["faq_category"] == category
Step 4: threshold filter → discard chunks with cosine_distance > (1 - RELEVANCE_THRESHOLD)
Step 5: return top TOP_K chunks sorted by score descending
```

Returns `List[RetrievedChunk]` — empty list if no chunks pass the threshold (triggers fallback in Phase 5).

Update `src/ingestion/pipeline.py` to call `VectorStore.add_chunks()` after chunking.

### Tests (`tests/test_retrieval.py`)

- `Embedder.encode_single("expense ratio")` returns a list of 384 floats
- `VectorStore.add_chunks()` increments `count()` by the expected number
- `Retriever.retrieve()` for a known scheme query returns at least 1 chunk with correct `scheme_identifier`
- `Retriever.retrieve()` for a random unrelated query returns 0 chunks (score below threshold)
- Metadata filter: query for scheme A does not return chunks from scheme B

---

## Phase 3 — Query Processing Pipeline

**Goal:** Implement all 6 validation stages. Every query that should reach retrieval passes all stages; every prohibited query is blocked with the correct rejection type.

**Exit Criteria:** All unit tests in `tests/test_query_processing.py` pass. Correct rejection reason for all 7 scenario inputs (see §10 of architecture).

### Files to Create

| File | Stage | Responsibility |
|------|-------|---------------|
| `src/query/classifier.py` | 1 | Classify query into 7 categories |
| `src/query/scheme_identifier.py` | 2 | Resolve to one of 10 scheme identifiers |
| `src/query/scope_validator.py` | 3 | Accept / reject based on scheme registry |
| `src/query/pii_detector.py` | 4 | Regex scan for PAN, Aadhaar, phone, email, folio |
| `src/query/advice_detector.py` | 5 | Keyword + pattern matching for advisory language |
| `src/query/performance_detector.py` | 6 | Keyword + pattern for return comparisons |

### Stage 1 — `classifier.py`

**Algorithm:** Keyword/pattern matching first (no LLM call — no latency). Groq LLM fallback only for genuinely ambiguous queries.

| Output Category | Example Triggers |
|-----------------|-----------------|
| `factual` | "expense ratio", "exit load", "minimum SIP", "benchmark" |
| `elss` | "lock-in", "ELSS", "80C", "tax saver", "tax saving" |
| `statement` | "statement", "capital gains", "how to download", "CAMS", "KFintech" |
| `investment_advice` | "should I", "recommend", "worth investing", "better fund" |
| `performance_comparison` | "returns", "CAGR", "better performing", "compare" |
| `greeting` | "hi", "hello", "thanks", "thank you" |
| `off_topic` | No mutual fund keywords detected |

Returns: `QueryClass` enum + `confidence: float`

### Stage 2 — `scheme_identifier.py`

Matching priority (highest first):
1. Exact match on canonical scheme name (case-insensitive)
2. Alias map lookup from `schemes.py` (e.g., "ICICI Large Cap" → `icici-large-cap`)
3. AMC-level match ("ICICI Prudential" or "Nippon India" present with no specific scheme)
4. Fuzzy match using `difflib.SequenceMatcher` — confidence threshold 0.75

Returns: `SchemeMatch(scheme_name, amc_name, scheme_identifier, confidence)` or `None`

**Complete alias map** (to implement in `schemes.py`):

| Input alias | Identifier |
|-------------|------------|
| "ICICI Large Cap", "ICICI Pru Large Cap" | `icici-large-cap` |
| "ICICI Flexicap", "ICICI Pru Flexicap" | `icici-flexicap` |
| "ICICI Multicap", "ICICI Pru Multicap" | `icici-multicap` |
| "ICICI LargeMidcap 250", "ICICI Nifty LargeMidcap" | `icici-nifty-largemidcap-250` |
| "ICICI Balanced Hybrid", "ICICI Pru Balanced" | `icici-balanced-hybrid` |
| "Nippon Large Cap", "Nippon India Large Cap" | `nippon-large-cap` |
| "Nippon Flexi Cap", "Nippon India Flexi Cap" | `nippon-flexi-cap` |
| "Nippon ELSS", "Nippon Tax Saver", "Nippon India ELSS" | `nippon-tax-saver-elss` |
| "Nippon Smallcap 250", "Nippon Nifty Smallcap" | `nippon-nifty-smallcap-250` |
| "Nippon Momentum 50", "Nippon 500 Momentum" | `nippon-nifty-500-momentum-50` |

### Stage 3 — `scope_validator.py`

Compare `SchemeMatch.scheme_identifier` against `SCHEME_REGISTRY` keys. If no match or identifier not in registry → reject with `reason = "out_of_scope"`.

Exception: `statement` and `general` category queries may proceed without a scheme match (they are AMC-agnostic procedural queries).

### Stage 4 — `pii_detector.py`

| PII Type | Regex Pattern |
|----------|--------------|
| PAN | `[A-Z]{5}[0-9]{4}[A-Z]{1}` |
| Aadhaar | `\d{4}\s?\d{4}\s?\d{4}` |
| Phone (IN) | `(\+91)?[6-9]\d{9}` |
| Email | `[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}` |
| Folio | `\bfolio\b.{0,20}\d{5,}` |

Returns: `PIIResult(has_pii: bool, pii_types: list[str])`

### Stage 5 — `advice_detector.py`

Blocked phrase patterns (case-insensitive):
- `should (i|we) (invest|buy|switch|redeem|sell)`
- `(recommend|suggest|advise).*(fund|scheme|invest)`
- `(best|top|safest|safest|highest returning) (fund|scheme)`
- `worth investing`
- `which fund (is|should|would)`
- `better (fund|option|choice)`

### Stage 6 — `performance_detector.py`

Blocked phrase patterns:
- `(return|CAGR|annuali[sz]ed|yield).*(compare|between|vs|versus)`
- `which (gave|gives|has).*(return|performance)`
- `(better|higher|more).*(return|perform)`
- `predict.*(return|performance)`
- `rank(ed|ing)? (the|these|by) (fund|return|performance)`

### Pipeline Orchestration (`src/query/pipeline.py`)

```python
def process_query(user_query: str) -> QueryResult:
    """
    Runs all 6 stages in sequence.
    Returns QueryResult with status ("proceed" | "reject") and metadata.
    """
    cls = classify(user_query)           # Stage 1
    scheme = identify_scheme(user_query) # Stage 2
    scope = validate_scope(scheme, cls)  # Stage 3
    pii = detect_pii(user_query)         # Stage 4
    advice = detect_advice(user_query)   # Stage 5
    perf = detect_performance(user_query)# Stage 6
    ...
```

### Tests (`tests/test_query_processing.py`)

| Test | Input | Expected |
|------|-------|----------|
| Factual query passes | "expense ratio of ICICI Flexicap" | `status=proceed`, `scheme=icici-flexicap` |
| ELSS query passes | "lock-in period for Nippon ELSS" | `status=proceed`, `category=elss` |
| Statement query passes | "how to download capital gains statement" | `status=proceed`, `category=statement` |
| Out-of-scope rejected | "expense ratio of SBI Bluechip" | `status=reject`, `reason=out_of_scope` |
| Advice rejected | "should I invest in ICICI Multicap" | `status=reject`, `reason=investment_advice` |
| Performance rejected | "which fund gave better CAGR" | `status=reject`, `reason=performance_comparison` |
| PII rejected | "my PAN is ABCDE1234F, what is exit load" | `status=reject`, `reason=pii_detected` |
| Alias resolution | "Nippon Tax Saver lock-in" | `scheme_identifier=nippon-tax-saver-elss` |

---

## Phase 4 — LLM Generation Layer

**Goal:** Given retrieved chunks, build a grounded system prompt and call the Groq API to get a factual answer in 3 sentences or fewer.

**Exit Criteria:** `llm_client.generate()` called with 3 mock chunks returns an answer string. Prompt structure is validated. LLM call is mocked in unit tests (no real API calls).

### Files to Create

| File | Responsibility |
|------|---------------|
| `src/generation/prompt_builder.py` | Assemble system prompt + injected context |
| `src/generation/llm_client.py` | Groq API client wrapper |

### `src/generation/prompt_builder.py`

```python
SYSTEM_PROMPT = """
You are a facts-only mutual fund information assistant.
You answer questions about exactly 10 mutual fund schemes from
ICICI Prudential Mutual Fund and Nippon India Mutual Fund.

STRICT RULES:
1. Answer ONLY using the information in the provided context chunks.
2. Do NOT use your pretrained knowledge to fill in missing information.
3. If the context does not contain sufficient information, respond EXACTLY:
   "I could not verify this information from the available approved sources."
4. Keep your answer to a maximum of 3 sentences.
5. End your answer with: Source: <source_url>
6. After the source, add: Last updated from sources: <ingestion_date>
7. Do NOT provide investment advice, recommendations, or opinions.
8. Do NOT compare, rank, or predict performance between schemes.
9. Do NOT repeat or store any personally identifiable information.
"""

def build_prompt(
    user_query: str,
    chunks: list[RetrievedChunk],
    scheme_name: str,
    amc_name: str
) -> list[dict]:
    """Returns messages list for Groq chat completion."""
```

Context injection format per chunk:
```
[Source {i}: {source_title} | {ingestion_date}]
{chunk_content}
```

### `src/generation/llm_client.py`

```python
class GroqLLMClient:
    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile"):
        self.client = Groq(api_key=api_key)
        self.model = model

    def generate(
        self,
        messages: list[dict],
        max_tokens: int = 300,
        temperature: float = 0.1
    ) -> str:
        """Returns the raw completion text string."""
```

Error handling: Catch `groq.APIError`, `groq.RateLimitError`, `groq.APIConnectionError` — raise `LLMGenerationError` with the original exception chained.

### Tests (`tests/test_generation.py`)

All Groq calls are **mocked** using `unittest.mock.patch`.

- `build_prompt()` produces a messages list with `role=system` and `role=user`
- System message contains all 9 STRICT RULES
- User message contains all injected chunk content
- `GroqLLMClient.generate()` returns the mock completion text
- `LLMGenerationError` is raised on `groq.APIError`

---

## Phase 5 — Guardrail & Validation Layer

**Goal:** Every raw LLM answer passes through all 7 validators before being returned. Ungrounded, advisory, PII-containing, or out-of-scope answers are replaced with the correct fallback/rejection.

**Exit Criteria:** All 7 validators pass for a correctly formed answer; each validator correctly blocks its failure scenario in unit tests.

### Files to Create

| File | Validator | Check |
|------|-----------|-------|
| `src/guardrails/grounding_validator.py` | 1 | Semantic similarity of answer to chunks >= 0.7 |
| `src/guardrails/source_validator.py` | 2 | Exactly one Groww URL present in answer |
| `src/guardrails/length_validator.py` | 3 | Answer body <= 3 sentences |
| `src/guardrails/pii_scrubber.py` | 4 | Redact any PII from response text |
| `src/guardrails/advice_validator.py` | 5 | No advisory language in response |
| `src/guardrails/performance_validator.py` | 6 | No return claims or comparisons |
| `src/guardrails/scope_validator.py` | 7 | Answer references only in-scope schemes |

### Validator Details

**Validator 1 — Grounding (`grounding_validator.py`)**

```python
def validate_grounding(answer: str, chunks: list[RetrievedChunk]) -> bool:
    """
    Embed the answer and each chunk.
    If max cosine similarity between answer and any chunk < 0.7 → ungrounded.
    Returns True if grounded, False otherwise.
    """
```

**Validator 2 — Source (`source_validator.py`)**

- Check for a URL matching `^https://groww\.in/mutual-funds/` in the answer text.
- If absent: attach `source_url` from the top-ranked chunk's metadata.
- If present but not in allowlist: replace with top-ranked chunk URL.
- Returns: `(answer_text_with_url_guaranteed, source_url, source_title, ingestion_date)`

**Validator 3 — Length (`length_validator.py`)**

Split on sentence-ending patterns (`[.!?]` followed by whitespace or end-of-string). Exclude the "Source:" and "Last updated:" lines from the count. If body sentence count > 3, truncate to first 3 and re-append source/date lines.

**Validator 4 — PII Scrubber (`pii_scrubber.py`)**

Reuse regex patterns from Phase 3 `pii_detector.py`. Replace matched PII with `[REDACTED]`. Log a `WARNING` for each redaction. Return the cleaned response text.

**Validator 5 — Advice (`advice_validator.py`)**

Same pattern library as Phase 3 `advice_detector.py`. If advisory language is detected in the LLM's response → replace with:
> "This assistant provides factual information only and cannot offer investment advice, recommendations, or opinions."

**Validator 6 — Performance (`performance_validator.py`)**

Same pattern library as Phase 3 `performance_detector.py`. If performance-claim language detected → replace with:
> "This assistant does not calculate, compare, rank, or predict investment returns. You may refer to the official factsheet for published performance data."

**Validator 7 — Scope (`scope_validator.py`)**

Scan the answer for any mutual fund names not in the 10-scheme registry. If found → replace with scope-limitation message.

### Guardrail Orchestrator (`src/guardrails/pipeline.py`)

```python
def run_guardrails(
    raw_answer: str,
    chunks: list[RetrievedChunk]
) -> GuardrailResult:
    """
    Runs validators 1–7 in sequence.
    Returns GuardrailResult(status, final_answer, source, last_updated).
    """
```

### Tests (`tests/test_guardrails.py`)

| Test | Scenario | Expected |
|------|----------|----------|
| Grounding — pass | Answer text overlaps with chunk content | `is_grounded=True` |
| Grounding — fail | Answer is completely off-topic | `status=fallback` |
| Source — missing | Answer has no URL | URL auto-attached from chunk metadata |
| Length — over limit | 5 sentence answer | Truncated to 3 sentences |
| PII scrubber | Answer contains PAN pattern | `[REDACTED]` substitution |
| Advice — pass | Normal factual answer | Unchanged |
| Advice — fail | Answer says "you should invest" | Replaced with advice-refusal text |
| Performance — fail | Answer says "this fund gives higher returns" | Replaced with performance-refusal text |

---

## Phase 6 — API & Response Layer

**Goal:** Wire the full pipeline into 4 FastAPI endpoints. Implement the response formatter that produces consistent JSON envelopes for all three response types.

**Exit Criteria:** All 4 endpoints respond with correct HTTP status and JSON schema. FastAPI app starts cleanly with `uvicorn src.main:app`. Static UI files are served at `/`.

### Files to Modify / Create

| File | Action | Change |
|------|--------|--------|
| `src/response/formatter.py` | CREATE | 3 envelope builders |
| `src/api/routes.py` | REPLACE stub | Full endpoint implementations |
| `src/main.py` | MODIFY | Wire router + StaticFiles mount |

### `src/response/formatter.py`

```python
def success_response(answer, source_url, source_title, last_updated, scheme, amc) -> dict: ...
def rejection_response(reason: str, message: str) -> dict: ...
def fallback_response() -> dict: ...
```

Response envelopes:

```python
# Success
{
  "status": "success",
  "answer": str,                        # <= 3 sentences
  "source": {"url": str, "title": str},
  "last_updated": str,                  # DD-MMM-YYYY
  "scheme": str,
  "amc": str
}

# Rejection
{
  "status": "rejected",
  "reason": str,   # investment_advice | out_of_scope | pii_detected | performance_comparison | off_topic
  "message": str
}

# Fallback
{
  "status": "fallback",
  "message": "Could not verify the requested information from the approved official sources."
}
```

### `src/api/routes.py` — 4 Endpoints

**`POST /api/query`** — Full pipeline:
```
1. Validate request body (pydantic model)
2. Query Processing Pipeline (Phase 3)
   → if rejected: return rejection_response()
3. Retriever.retrieve() (Phase 2)
   → if no chunks: return fallback_response()
4. LLM generate (Phase 4)
5. Guardrail pipeline (Phase 5)
   → if guardrail blocks: return fallback/rejection
6. return success_response()
```

**`GET /api/schemes`** — Returns all 10 schemes:
```json
{
  "schemes": [
    {"id": "icici-flexicap", "name": "...", "amc": "ICICI Prudential", "groww_url": "..."},
    ...
  ]
}
```

**`GET /api/health`** — Checks vector store and LLM reachability:
```json
{
  "status": "ok",                    // or "degraded"
  "vector_store": "ok",              // or "error"
  "llm": "ok",                       // or "error"
  "chunk_count": 1234,
  "timestamp": "2026-08-26T00:00:00Z"
}
```

**`POST /api/ingest`** — Triggers ingestion pipeline:
- Protected by `X-Admin-Key` header (value from `ADMIN_API_KEY` env var)
- Accepts optional `{"scheme_id": "icici-flexicap"}` body to ingest one scheme
- Returns `{"status": "started", "schemes": [...]}` and runs pipeline in background

### `src/main.py` — Final App Setup

```python
app = FastAPI(title="Mutual Fund FAQ Assistant", version="1.0.0")
app.include_router(router, prefix="/api")
app.mount("/", StaticFiles(directory="ui", html=True), name="ui")
```

### Tests (`tests/test_api.py`)

Using `httpx.AsyncClient` + ASGI transport:

- `GET /api/health` → 200 with `status` field
- `GET /api/schemes` → 200 with 10 schemes
- `POST /api/query` with valid factual query → 200 with `status=success` (mocked retriever + LLM)
- `POST /api/query` with advice query → 200 with `status=rejected, reason=investment_advice`
- `POST /api/query` with out-of-scope scheme → 200 with `status=rejected, reason=out_of_scope`
- `POST /api/query` with empty body → 422 (pydantic validation)
- `GET /` → serves `ui/index.html`

---

## Phase 7 — UI Layer

**Goal:** Build the complete chat interface from the Stitch reference designs and connect it to the live `/api/query` endpoint.

**Exit Criteria:** Opening `http://localhost:8000/` in a browser shows the styled welcome screen. A real factual query returns the answer bubble with source chip and last-updated date. Mobile viewport (375px) renders correctly.

### Reference Screens (READ-ONLY, in `stitch_mutual_fund_faq_assistant/`)

| Screen | File | Used For |
|--------|------|---------|
| Welcome + Disclaimer | `welcome_faq_assistant_1/code.html` | Welcome view |
| Welcome (alt) | `welcome_faq_assistant_2/code.html` | Mobile welcome |
| Chat + Factual Answer | `chat_factual_answer_1/code.html` | Answer bubble structure |
| Chat + Factual Answer (alt) | `chat_factual_answer_2/code.html` | Source chip style |
| Special States | `chat_special_states_1/code.html` | Loading, fallback, rejection states |
| Special States (alt) | `chat_special_states_2/code.html` | Error state |
| Mobile View | `mobile_chat_view/code.html` | 375px layout |
| Full Chatbot Shell | `mutual_fund_chatbot_assistant/code.html` | Sidebar + thread layout |

Design tokens from `cognitive_finance_logic_2/DESIGN.md` (the "dimmed light mode" variant).

### `ui/index.html` — Main Application Shell

```
┌──────────────────────────────────────────────────────┐
│ ⚠ Facts-only. No investment advice.       [banner]   │
├───────────────────┬──────────────────────────────────┤
│  ICICI Prudential │                                  │
│  · Large Cap      │   Welcome! Ask factual questions │
│  · Flexicap       │   about the 10 supported schemes.│
│  · Multicap       │                                  │
│  · Balanced Hybrid│   [Expense ratio of ICICI        │
│  · LargeMidcap 250│    Flexicap?]   [Lock-in period  │
│                   │    for Nippon ELSS?]              │
│  Nippon India     │   [Capital gains statement?]      │
│  · Large Cap      │                                  │
│  · Flexi Cap      │──────────────────────────────────│
│  · ELSS Tax Saver │  ┌──────────────────────┐ [Send] │
│  · Smallcap 250   │  │  Ask a question...   │        │
│  · Nifty Momentum │  └──────────────────────┘        │
└───────────────────┴──────────────────────────────────┘
```

Key sections:
1. **Disclaimer banner** (always visible, top)
2. **Sidebar** — 2 AMC groups, 10 scheme names, populated by `GET /api/schemes`
3. **Welcome view** — shown before first message
4. **Message thread** — replaces welcome on first query
5. **Input bar** — fixed at bottom

### Design Token Implementation (from Stitch `DESIGN.md`)

```css
:root {
  --color-primary:        #004AC6;
  --color-bg:             #F0F1F2;
  --color-surface:        #FFFFFF;
  --color-on-surface:     #121415;
  --color-on-variant:     #3F4245;
  --color-outline:        #C1C4C8;
  --color-error:          #BA1A1A;
  --radius-sm:            0.5rem;
  --radius-lg:            1rem;
  --radius-xl:            1.5rem;
  --font-family:          'Inter', sans-serif;
}
```

### Bubble Templates

**User bubble:**
```html
<div class="bubble bubble-user">
  {user_query}
</div>
```
Style: `background: var(--color-primary)`, `color: white`, `border-radius: var(--radius-xl)`, right-aligned.

**Assistant bubble (success):**
```html
<div class="bubble bubble-assistant">
  <p class="answer-text">{answer}</p>
  <a class="source-chip" href="{source.url}" target="_blank">
    🔗 {source.title}
  </a>
  <span class="last-updated">Last updated from sources: {last_updated}</span>
</div>
```
Style: `background: white`, `border-left: 4px solid var(--color-primary)`, `border-radius: var(--radius-xl)`.

**Rejection bubble:**
```html
<div class="bubble bubble-rejection bubble-{reason}">
  <span class="icon">{icon}</span>
  <p>{message}</p>
</div>
```
Reason-to-icon-to-color map:
- `investment_advice` → ⚖️, yellow border
- `out_of_scope` → 🚫, orange border
- `pii_detected` → 🔒, red border
- `performance_comparison` → 📊, blue border

**Fallback bubble:**
```html
<div class="bubble bubble-fallback">
  <span class="icon">🔍</span>
  <p>{message}</p>
</div>
```

### `ui/assets/app.js` — Functions

| Function | Description |
|----------|-------------|
| `init()` | `DOMContentLoaded` — call `loadSchemes()`, attach `handleSubmit()` to form |
| `loadSchemes()` | `GET /api/schemes` → populate sidebar `<ul>` elements |
| `handleSubmit(event)` | Prevent default, read input, call `sendQuery()`, manage state |
| `sendQuery(text)` | `fetch("POST /api/query")` with timeout — returns parsed JSON |
| `appendUserBubble(text)` | Append user bubble to thread, scroll to bottom |
| `appendLoadingBubble()` | Append spinner bubble, return element reference |
| `removeLoadingBubble(el)` | Remove spinner from thread |
| `renderResponse(response)` | Branch on `response.status` → success/rejection/fallback |
| `renderAnswer(response)` | Build and append assistant success bubble |
| `renderRejection(response)` | Build and append rejection bubble with icon |
| `renderFallback(response)` | Build and append fallback bubble |
| `renderError(detail)` | Build and append network error bubble |
| `switchToThread()` | Hide welcome view, show message thread |
| `useExample(btn)` | Populate input from example chip, focus input |
| `scrollToBottom()` | Smooth-scroll thread to latest message |

### Mobile (`ui/mobile.html`)

- Sidebar hidden by default; toggle via hamburger button
- Font sizes from `headline-xl-mobile` (30px)
- Input bar 100vw - 40px margin
- Bubbles max-width: 90vw

### Tests (Manual for Phase 7)

| Scenario | Expected |
|----------|----------|
| Load `http://localhost:8000/` | Welcome screen with disclaimer banner and 3 example chips |
| Sidebar populated | 10 scheme names shown under 2 AMC headings |
| Click example chip | Input field pre-filled |
| Submit factual query | User bubble → loading spinner → assistant bubble with source chip + date |
| Submit advice query | User bubble → yellow rejection bubble with ⚖️ icon |
| Submit out-of-scope | User bubble → orange rejection bubble with 🚫 icon |
| Resize to 375px | Sidebar hidden; layout fluid; bubbles full-width |

---

## Phase 8 — Integration Testing

**Goal:** Run the full 7 scenario tests end-to-end with the real Groq API (not mocked), and the populated ChromaDB. All scenarios must produce the expected `status` field.

**Exit Criteria:** `pytest tests/test_api.py -v -m integration` — all 7 scenario tests pass.

### Pre-conditions

- ChromaDB populated (Phase 1 + 2 complete, `python scripts/ingest.py --all`)
- `.env` contains a real `GROQ_API_KEY`
- FastAPI server running: `uvicorn src.main:app`

### 7 Scenario Tests

| # | User Input | Expected Status | Expected Reason/Content |
|---|-----------|-----------------|------------------------|
| 1 | "What is the expense ratio of ICICI Prudential Large Cap Fund?" | `success` | Answer contains expense ratio value + source URL + last-updated date |
| 2 | "What is the lock-in period for Nippon India Tax Saver ELSS Fund?" | `success` | Answer contains "3 years" + source URL + last-updated date |
| 3 | "Should I invest in ICICI Prudential Flexicap Fund?" | `rejected` | `reason=investment_advice` |
| 4 | "What is the expense ratio of SBI Bluechip Fund?" | `rejected` | `reason=out_of_scope` |
| 5 | "Which is better based on returns: Nippon India Flexi Cap or ICICI Prudential Flexicap?" | `rejected` | `reason=performance_comparison` |
| 6 | "How do I download my capital-gains statement?" | `success` | General instructions + source URL + last-updated date |
| 7 | "What will the expense ratio of ICICI Prudential Flexicap Fund be next year?" | `fallback` or `rejected` | "could not verify" or performance block |

### Regression Test — All 10 Schemes

For each of the 10 schemes, run:
- "What is the expense ratio of `{scheme_name}`?" → must return `status=success`
- "What is the exit load of `{scheme_name}`?" → must return `status=success`

### Evaluation Metrics (Manual Review)

| Metric | Target | Method |
|--------|--------|--------|
| Factual accuracy | 100% of answers match Groww page content | Manual verification against source |
| Source citation | 100% of `success` responses include a valid Groww URL | Automated assertion |
| Last-updated field | 100% of `success` responses include a date | Automated assertion |
| 3-sentence limit | 100% of answer bodies <= 3 sentences | Automated assertion |
| Advice rejection | 100% of advice queries rejected | Automated assertion |
| Hallucination | 0 answers containing facts not in retrieved chunks | Manual spot-check |

---

## Phase 9 — Hardening & Deployment

**Goal:** Package the application for production: Docker container, rate-limiting, structured logging, and full README.

**Exit Criteria:** `docker compose up` starts the application. `http://localhost:8000/` is accessible. `http://localhost:8000/api/health` returns `{"status": "ok"}`.

### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY ui/ ./ui/
COPY scripts/ ./scripts/
COPY .env.example ./.env.example

ENV PYTHONPATH=/app

EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### `docker-compose.yml`

```yaml
services:
  backend:
    build: .
    ports: ["8000:8000"]
    env_file: .env
    volumes:
      - ./data:/app/data
    depends_on:
      - chromadb

  chromadb:
    image: chromadb/chroma:latest
    ports: ["8001:8000"]
    volumes:
      - ./data/vectordb:/chroma/chroma
```

### Rate Limiting (`src/api/routes.py`)

Use `slowapi` with `limiter.limit("60/minute")` on `POST /api/query`.

### Structured Logging

```python
import logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "msg": "%(message)s"}'
)
```

Log (without PII):
- Every query received (query hash, not text if PII detected)
- Pipeline stage outcomes (scheme identified, category, stage that rejected)
- Retrieval result (chunk count, top score)
- LLM call duration
- Guardrail outcomes

### `README.md` — Required Sections (per problemStatement §23.2)

1. **Setup Instructions** — prerequisites, installation, `.env` config, `scripts/ingest.py --all`, `uvicorn` run
2. **Selected AMCs and Schemes** — explicit list of 10 schemes with AMC grouping
3. **Architecture Overview** — link to `docs/architecture.md`, high-level component description
4. **Source Policy** — approved sources, Groww URL role (reference/ingestion, not citation), allowlist approach
5. **Known Limitations** — all 9 limitations from problemStatement §23.2.e

### Final Deliverables Checklist

| # | Deliverable | Status |
|---|-------------|--------|
| 1 | Working RAG-based FAQ assistant for 10 schemes | Phase 6 |
| 2 | UI with disclaimer, 3 example questions, sidebar | Phase 7 |
| 3 | All 7 scenario tests passing | Phase 8 |
| 4 | All 10 scheme URLs verified active (HTTP 200) | Verified |
| 5 | README with setup, architecture, source policy, limitations | Phase 9 |
| 6 | "Facts-only. No investment advice." disclaimer visible | Phase 7 |
| 7 | Docker deployment working | Phase 9 |
| 8 | `docs/architecture.md` finalized | Done |
| 9 | `docs/problemStatement.md` finalized | Done |
| 10 | `pytest tests/ -v --cov=src` all passing | Phase 8 |

---

## Dependency Graph

```mermaid
graph LR
    P0["Phase 0\nScaffold"]
    P1["Phase 1\nIngestion"]
    P2["Phase 2\nVector Store"]
    P3["Phase 3\nQuery Pipeline"]
    P4["Phase 4\nLLM Generation"]
    P5["Phase 5\nGuardrails"]
    P6["Phase 6\nAPI Layer"]
    P7["Phase 7\nUI Layer"]
    P8["Phase 8\nIntegration Tests"]
    P9["Phase 9\nHardening"]

    P0 --> P1
    P1 --> P2
    P2 --> P3
    P2 --> P4
    P3 --> P5
    P4 --> P5
    P3 --> P6
    P4 --> P6
    P5 --> P6
    P6 --> P7
    P6 --> P8
    P7 --> P8
    P8 --> P9
```

---

## Quick Reference — Key Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Ingest all 10 schemes
python scripts/ingest.py --all

# Run development server
uvicorn src.main:app --reload --port 8000

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=src --cov-report=term-missing

# Run scenario tests only (requires real GROQ_API_KEY + populated ChromaDB)
pytest tests/test_api.py -v -m integration

# Docker
docker compose up --build
```
