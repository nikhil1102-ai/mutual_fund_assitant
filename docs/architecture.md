# Architecture – RAG-Based Mutual Fund FAQ Assistant

> **Derived from:** [problemStatement.md](file:///d:/nextleap/RAG-Mutual_Fund/docs/problemStatement.md)
> **Date:** 26-Aug-2026 · **Status:** Approved

---

## 1. Overview

The system is a **controlled, facts-only Retrieval-Augmented Generation (RAG) assistant** that answers factual questions about exactly **10 predefined mutual fund schemes** from ICICI Prudential Mutual Fund and Nippon India Mutual Fund.

**Core constraints:**
- Retrieves information only from approved official public sources (Groww scheme pages used as ingestion source)
- Every answer is grounded in retrieved context — no model hallucination
- Every answer includes **one source link** and **"Last updated from sources: \<date\>"**
- Maximum **3 sentences** per answer
- Zero investment advice, zero PII, zero performance comparisons

---

## 2. In-Scope Schemes

| # | Scheme | AMC | Identifier |
|---|--------|-----|------------|
| 1 | ICICI Prudential Nifty LargeMidcap 250 Index Fund – Direct Growth | ICICI Prudential | `icici-nifty-largemidcap-250` |
| 2 | ICICI Prudential Balanced Hybrid Fund – Direct Growth | ICICI Prudential | `icici-balanced-hybrid` |
| 3 | ICICI Prudential Large Cap Fund – Direct Growth | ICICI Prudential | `icici-large-cap` |
| 4 | ICICI Prudential Flexicap Fund – Direct Growth | ICICI Prudential | `icici-flexicap` |
| 5 | ICICI Prudential Multicap Fund – Direct Growth | ICICI Prudential | `icici-multicap` |
| 6 | Nippon India Nifty 500 Momentum 50 Index Fund – Direct Growth | Nippon India | `nippon-nifty-500-momentum-50` |
| 7 | Nippon India Large Cap Fund – Direct Growth | Nippon India | `nippon-large-cap` |
| 8 | Nippon India Flexi Cap Fund – Direct Growth | Nippon India | `nippon-flexi-cap` |
| 9 | Nippon India Tax Saver ELSS Fund – Direct Growth | Nippon India | `nippon-tax-saver-elss` |
| 10 | Nippon India Nifty Smallcap 250 Index Fund – Direct Growth | Nippon India | `nippon-nifty-smallcap-250` |

### Reference URLs (Scheme Identification / Ingestion Source)

These Groww URLs are used **as the ingestion source** to fetch scheme-specific factual content. Per problem statement §7, Groww URLs are not used.

| Scheme | Groww URL |
|--------|-----------|
| ICICI Prudential Nifty 500 Index Fund | https://groww.in/mutual-funds/icici-prudential-nifty-500-index-fund-direct-growth |
| ICICI Prudential Balanced Advantage | https://groww.in/mutual-funds/icici-prudential-balanced-advantage-fund-direct-growth |
| ICICI Prudential Large Cap | https://groww.in/mutual-funds/icici-prudential-large-cap-fund-direct-growth |
| ICICI Prudential Flexicap | https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth |
| ICICI Prudential Multicap | https://groww.in/mutual-funds/icici-prudential-multicap-fund-direct-growth |
| Nippon India Nifty 500 Momentum 50 | https://groww.in/mutual-funds/nippon-india-nifty-500-momentum-50-index-fund-direct-growth |
| Nippon India Large Cap | https://groww.in/mutual-funds/nippon-india-large-cap-fund-direct-growth |
| Nippon India Flexi Cap | https://groww.in/mutual-funds/nippon-india-flexi-cap-fund-direct-growth |
| Nippon India Tax Saver ELSS | https://groww.in/mutual-funds/nippon-india-elss-tax-saver-fund-direct-growth |
| Nippon India Nifty Smallcap 250 | https://groww.in/mutual-funds/nippon-india-nifty-smallcap-250-index-fund-direct-growth |

---

## 3. System Architecture

### 3.1 High-Level Flow

```mermaid
flowchart TD
    U["User (Browser)"]
    UI["UI Layer\n(HTML + TailwindCSS + Vanilla JS)"]
    API["FastAPI Backend\n/api/query · /api/schemes\n/api/health · /api/ingest"]
    QP["Query Processing\n(6-stage pipeline)"]
    RET["RAG Retrieval\n(Embedding + ChromaDB)"]
    GEN["LLM Generation\n(Groq — Llama 3.3 70B)"]
    GR["Guardrail Layer\n(7 validators)"]
    FMT["Response Formatter"]
    KB["ChromaDB\nVector Store"]
    ING["Ingestion Pipeline\n(Groww → parse → chunk → embed)"]
    SRC["Groww Scheme Pages\n(10 URLs)"]

    U -->|"HTTP fetch()"| UI
    UI -->|"POST /api/query"| API
    API --> QP
    QP -->|"Blocked"| FMT
    QP -->|"Passed"| RET
    RET -->|"Query"| KB
    KB -->|"Top-K chunks"| RET
    RET -->|"No chunks"| FMT
    RET -->|"Chunks"| GEN
    GEN -->|"Raw answer"| GR
    GR -->|"Failed"| FMT
    GR -->|"Passed"| FMT
    FMT -->|"JSON response"| API
    API -->|"JSON"| UI
    ING -->|"Embed + store"| KB
    SRC -->|"fetch HTML"| ING
```

---

### 3.2 API Layer (FastAPI)

All client-server communication goes through a single **FastAPI** application that also serves the static UI.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/query` | Full pipeline: classify → validate → retrieve → generate → guard → respond |
| `GET` | `/api/schemes` | Returns all 10 supported schemes with AMC info |
| `GET` | `/api/health` | Health check — vector store connectivity + LLM ping |
| `POST` | `/api/ingest` | Triggers full knowledge-base refresh (admin protected) |
| `GET` | `/` | Serves static `ui/` directory (HTML/JS/CSS) |

**Request model (`POST /api/query`):**

```json
{
  "query": "What is the expense ratio of ICICI Prudential Large Cap Fund?",
  "session_id": "optional-uuid"
}
```

**Success response:**

```json
{
  "status": "success",
  "answer": "The expense ratio of ICICI Prudential Large Cap Fund Direct Growth is 0.85% per annum.",
  "source": {
    "url": "https://groww.in/mutual-funds/icici-prudential-large-cap-fund-direct-growth",
    "title": "ICICI Prudential Large Cap Fund – Scheme Information"
  },
  "last_updated": "15-Aug-2026",
  "scheme": "ICICI Prudential Large Cap Fund – Direct Growth",
  "amc": "ICICI Prudential"
}
```

**Rejection response:**

```json
{
  "status": "rejected",
  "reason": "investment_advice",
  "message": "This assistant provides factual information only and cannot offer investment advice."
}
```

**Fallback response:**

```json
{
  "status": "fallback",
  "message": "Could not verify the requested information from the approved official sources."
}
```

---

### 3.3 Query Processing Pipeline (6 Stages)

Every query passes through 6 sequential validation stages **before** RAG retrieval is attempted.

```mermaid
flowchart LR
    Q["User Query"]
    S1["Stage 1\nQuery Classification"]
    S2["Stage 2\nScheme Identification"]
    S3["Stage 3\nScope Validation"]
    S4["Stage 4\nPII Detection"]
    S5["Stage 5\nAdvice Detection"]
    S6["Stage 6\nPerformance Detection"]
    PASS["Proceed to Retrieval"]
    REJECT["Rejection Response"]

    Q --> S1
    S1 -->|"off_topic"| REJECT
    S1 -->|"factual/elss/statement"| S2
    S2 --> S3
    S3 -->|"out_of_scope"| REJECT
    S3 -->|"in_scope"| S4
    S4 -->|"PII detected"| REJECT
    S4 -->|"clean"| S5
    S5 -->|"advice detected"| REJECT
    S5 -->|"clean"| S6
    S6 -->|"performance query"| REJECT
    S6 -->|"clean"| PASS
```

#### Stage 1 — Query Classification (`src/query/classifier.py`)

| Category | Description | Action |
|----------|-------------|--------|
| `factual` | Specific scheme facts (expense ratio, exit load, SIP) | Proceed |
| `elss` | ELSS / lock-in / tax-saving queries | Proceed |
| `statement` | Statement download / service procedures | Proceed |
| `investment_advice` | "Should I buy", "best fund", "recommend" | Reject |
| `performance_comparison` | Returns, CAGR, rankings, comparisons | Reject |
| `greeting` | Hello, hi, thanks | Short response |
| `off_topic` | Unrelated to mutual funds | Reject |

**Approach:** Keyword/pattern matching first (no LLM call); Groq LLM fallback for ambiguous queries.

#### Stage 2 — Scheme Identification (`src/query/scheme_identifier.py`)

1. Exact match against 10 full scheme names (case-insensitive)
2. Alias/abbreviation map — e.g., "ICICI Large Cap" → full name
3. AMC-level matching — queries mentioning only "Nippon India" or "ICICI Pru"
4. Fuzzy matching — Levenshtein distance for partial names

Returns: `scheme_name`, `amc_name`, `scheme_identifier`, `confidence_score`

**Alias map examples:**

| Alias | Resolves to |
|-------|-------------|
| "ICICI Large Cap" | ICICI Prudential Large Cap Fund – Direct Growth |
| "ICICI Flexicap" | ICICI Prudential Flexicap Fund – Direct Growth |
| "Nippon ELSS" | Nippon India Tax Saver ELSS Fund – Direct Growth |
| "Nippon Flexi Cap" | Nippon India Flexi Cap Fund – Direct Growth |
| "Nippon Smallcap 250" | Nippon India Nifty Smallcap 250 Index Fund – Direct Growth |

#### Stage 3 — Scope Validation (`src/query/scope_validator.py`)

- **In scope:** Proceed to Stage 4
- **Out of scope:** Rejection — *"This assistant currently supports only the 10 specified ICICI Prudential and Nippon India mutual fund schemes."*

#### Stage 4 — PII Detection (`src/query/pii_detector.py`)

| PII Type | Pattern |
|----------|---------|
| PAN | `[A-Z]{5}[0-9]{4}[A-Z]{1}` |
| Aadhaar | `[0-9]{4}\s?[0-9]{4}\s?[0-9]{4}` |
| Phone | `(\+91)?[6-9][0-9]{9}` |
| Email | Standard RFC-5322 email regex |
| Folio / Account | Keyword detection + numeric pattern |

#### Stage 5 — Investment Advice Detection (`src/query/advice_detector.py`)

Trigger phrases: "should I", "recommend", "which is best", "worth investing", "better fund", "safest", "best performing".

#### Stage 6 — Performance Query Detection (`src/query/performance_detector.py`)

Trigger keywords: "returns", "CAGR", "annualized", "compare returns", "rank", "predict", "better performing", "outperformed".

---

### 3.4 RAG Retrieval Layer

#### Embedding Model

| Parameter | Value |
|-----------|-------|
| Model | `sentence-transformers/all-MiniLM-L6-v2` |
| Dimensions | 384 |
| Source | HuggingFace (local inference — no API cost) |
| Configurable via | `EMBEDDING_MODEL` in `.env` |

#### Vector Store (ChromaDB)

| Parameter | Value |
|-----------|-------|
| Engine | ChromaDB (persistent, local) |
| Storage path | `./data/vectordb/` |
| Similarity metric | Cosine similarity |
| Top-K | 5 (configurable via `VECTOR_DB_TOP_K`) |
| Relevance threshold | 0.7 (configurable via `RELEVANCE_THRESHOLD`) |

#### Retrieval Strategy (`src/retrieval/retriever.py`)

```
1. Embed query → 384-dim vector
2. Vector search → ChromaDB cosine similarity, top-K candidates
3. Metadata filtering:
   - filter by amc_name (from Stage 2)
   - filter by scheme_identifier (from Stage 2)
   - filter by faq_category (from Stage 1, if classified)
4. Relevance thresholding → discard chunks with score < 0.7
5. Return top-K chunks with full metadata
```

Returns: `List[RetrievedChunk]` with `content`, `source_url`, `source_title`, `ingestion_date`, `scheme_name`, `amc_name`, `faq_category`.

**No chunks returned → Fallback response** (no LLM call made).

---

### 3.5 Knowledge Base & Ingestion Pipeline

#### Ingestion Flow

```
Groww URLs (10) → HTTP Fetch → HTML Parse (BeautifulSoup4) →
Clean Text → Chunk → Metadata Tag → Embed → Store in ChromaDB
```

#### Source Configuration

| Parameter | Value |
|-----------|-------|
| Primary ingestion source | Groww scheme pages (10 URLs) |
| Source allowlist pattern | `^https://groww\.in/mutual-funds/.*` |
| Refresh schedule | Weekly (configurable via `REFRESH_SCHEDULE`) |
| Fetch method | `requests` library; Selenium fallback for JS-rendered content |
| Retry policy | 3 attempts, exponential backoff |

#### Chunking Strategy

| Parameter | Value |
|-----------|-------|
| Default strategy | `RecursiveCharacterTextSplitter` |
| Chunk size | 500 tokens (configurable via `CHUNK_SIZE`) |
| Overlap | 50 tokens (configurable via `CHUNK_OVERLAP`) |
| Separators | `["\n\n", "\n", ". ", " "]` |

> **Note:** Final chunking strategy is confirmed after content-structure analysis in Phase 1. Section-based or hybrid chunking may be preferred if Groww pages have clear structural boundaries.

#### Chunk Metadata Schema

| Field | Type | Description |
|-------|------|-------------|
| `chunk_id` | UUID v4 | Unique chunk identifier |
| `amc_name` | str | `"ICICI Prudential"` or `"Nippon India"` |
| `scheme_name` | str | Full official scheme name |
| `scheme_identifier` | str | Slug — e.g., `"icici-large-cap"` |
| `faq_category` | str | One of 10 categories (see below) |
| `source_url` | str | Groww page URL (ingestion source) |
| `source_title` | str | Scheme page title |
| `document_type` | str | `"scheme_page"`, `"factsheet"`, `"faq"` |
| `ingestion_date` | ISO date | Date content was fetched |
| `content_hash` | str | SHA-256 of chunk text (for dedup) |

#### FAQ Categories (10)

| Category | Description |
|----------|-------------|
| `expense_ratio` | TER, total expense ratio |
| `exit_load` | Exit load, redemption charges |
| `minimum_investment` | Min SIP, min lump sum |
| `elss_lockin` | ELSS lock-in period, tax saving |
| `riskometer` | Risk level, risk classification |
| `benchmark` | Index benchmark |
| `scheme_objective` | Fund objective, category |
| `performance` | Published factual performance data (factsheets only) |
| `statement_download` | Capital gains, account statements, procedures |
| `general` | Other scheme information |

---

### 3.6 LLM Generation Layer

#### Model

| Parameter | Value |
|-----------|-------|
| Provider | **Groq** (cloud inference) |
| Model | `llama-3.3-70b-versatile` |
| API endpoint | `https://api.groq.com/openai/v1` (OpenAI-compatible) |
| Authentication | `GROQ_API_KEY` environment variable |
| Max output tokens | ~200 (3 sentence limit) |
| Temperature | 0.1 (deterministic / factual) |
| Client library | `groq` Python package |

Groq provides **ultra-low latency** inference (typically < 1 second for Llama 3.3 70B), making it well-suited for an interactive FAQ assistant.

#### System Prompt (`src/generation/prompt_builder.py`)

```
You are a facts-only mutual fund information assistant.
You answer questions about exactly 10 mutual fund schemes from
ICICI Prudential Mutual Fund and Nippon India Mutual Fund.

STRICT RULES:
1. Answer ONLY using the information in the provided context chunks.
2. Do NOT use your pretrained knowledge to fill in missing information.
3. If the context does not contain sufficient information, respond:
   "I could not verify this information from the available approved sources."
4. Keep your answer to a maximum of 3 sentences.
5. Always include the source URL at the end of your answer.
6. Always append: "Last updated from sources: <ingestion_date>"
7. Do NOT provide investment advice, recommendations, or opinions.
8. Do NOT compare, rank, or predict performance between schemes.
9. Do NOT request, repeat, or store any personally identifiable information.

Context:
{retrieved_chunks}

Scheme: {scheme_name}
AMC: {amc_name}
User Question: {user_query}
```

---

### 3.7 Guardrail & Validation Layer (7 Validators)

Every LLM-generated answer passes through 7 sequential validators before being returned to the user.

```mermaid
flowchart LR
    ANS["Raw LLM Answer"]
    V1["1. Grounding\nValidator"]
    V2["2. Source\nValidator"]
    V3["3. Length\nValidator"]
    V4["4. PII\nScrubber"]
    V5["5. Advice\nValidator"]
    V6["6. Performance\nValidator"]
    V7["7. Scope\nValidator"]
    OUT["Validated Answer"]
    FB["Fallback Response"]

    ANS --> V1
    V1 -->|"ungrounded"| FB
    V1 -->|"grounded"| V2
    V2 --> V3
    V3 --> V4
    V4 --> V5
    V5 -->|"advice detected"| FB
    V5 --> V6
    V6 -->|"performance claim"| FB
    V6 --> V7
    V7 -->|"out-of-scope"| FB
    V7 --> OUT
```

| # | Validator | File | Check | On Failure |
|---|-----------|------|-------|------------|
| 1 | Grounding | `src/guardrails/grounding_validator.py` | Every claim maps to a retrieved chunk (semantic similarity >= 0.7) | Return "could not verify" fallback |
| 2 | Source | `src/guardrails/source_validator.py` | Exactly one valid source URL from the allowlist is present | Auto-attach URL from top-ranked chunk |
| 3 | Length | `src/guardrails/length_validator.py` | Answer body <= 3 sentences | Truncate to first 3 sentences |
| 4 | PII Scrubber | `src/guardrails/pii_scrubber.py` | Response contains no PII patterns | Redact and log warning |
| 5 | Advice | `src/guardrails/advice_validator.py` | No advisory language ("should invest", "recommend") | Return advice-refusal response |
| 6 | Performance | `src/guardrails/performance_validator.py` | No return calculations, comparisons, or predictions | Return comparison-refusal response |
| 7 | Scope | `src/guardrails/scope_validator.py` | Answer references only the 10 approved schemes | Return scope-limitation message |

---

### 3.8 Response Formatter (`src/response/formatter.py`)

**Success:**
```json
{
  "status": "success",
  "answer": "string (3 sentences max)",
  "source": { "url": "string", "title": "string" },
  "last_updated": "DD-MMM-YYYY",
  "scheme": "string",
  "amc": "string"
}
```

**Rejection:**
```json
{
  "status": "rejected",
  "reason": "investment_advice | out_of_scope | pii_detected | performance_comparison | off_topic",
  "message": "string (user-friendly explanation)"
}
```

**Fallback:**
```json
{
  "status": "fallback",
  "message": "Could not verify the requested information from the approved official sources."
}
```

---

## 4. UI Layer

### 4.1 Technology Stack

| Component | Technology |
|-----------|-----------|
| Structure | HTML5 (semantic) |
| Styling | TailwindCSS (CDN) |
| Icons | Material Symbols Outlined (Google Fonts CDN) |
| Typography | Inter (Google Fonts CDN) |
| Logic | Vanilla JS (no framework) |
| Build step | None — static files only |
| Serving | FastAPI `StaticFiles` mount at `/` |

### 4.2 Design System (from Stitch Reference Screens)

Source: `stitch_mutual_fund_faq_assistant/cognitive_finance_logic_1/DESIGN.md` + `cognitive_finance_logic_2/DESIGN.md`

**Persona:** Knowledge Assistant — professional, transparent, authoritative, calm. "Modern Minimalism."

**Color Palette:**

| Token | Value | Usage |
|-------|-------|-------|
| `primary` | `#004AC6` | Buttons, active states, focus rings, user bubble |
| `background` | `#F0F1F2` | App background |
| `surface-container-lowest` | `#FFFFFF` | AI chat bubbles, cards, input fields |
| `on-surface` | `#121415` | Primary text |
| `on-surface-variant` | `#3F4245` | Secondary text, AI response body |
| `outline-variant` | `#C1C4C8` | Card borders, structural hairlines |
| `error` | `#BA1A1A` | Error states |

**Typography (Inter):**

| Scale | Size / Weight | Usage |
|-------|--------------|-------|
| `headline-xl` | 36px / 700 | Welcome heading |
| `headline-lg` | 28px / 600 | Section headings |
| `body-md` | 16px / 400 | AI response text |
| `label-md` | 14px / 500 | Button labels, chips |
| `caption-sm` | 12px / 400 | Source citations, last-updated date |

**Spacing:** 8px base unit. Desktop max-width: 1200px. Mobile margins: 20px.

**Shape:** Standard radius 8px; Chat bubbles/cards use `rounded-xl` (24px).

### 4.3 Page Structure

#### `ui/index.html` — Main Application Shell

Assembled from `mutual_fund_chatbot_assistant/`, `welcome_faq_assistant_1/`, `welcome_faq_assistant_2/`:

| UI Region | Description |
|-----------|-------------|
| **Disclaimer Banner** | Prominent top bar: **"Facts-only. No investment advice."** |
| **Header** | Logo + assistant name |
| **Sidebar (desktop)** | 2 AMCs, 10 scheme names — populated via `GET /api/schemes` |
| **Welcome View** | Greeting, 3 example question chips, scope statement |
| **Message Thread** | Scrollable conversation history |
| **Input Bar** | Single text field + Send button |
| **Response Bubble** | Answer + source link chip + last-updated date |

#### `ui/states.html` — Special UI States

Adapted from `chat_special_states_1/` and `chat_special_states_2/`:

| State | Trigger | Display |
|-------|---------|---------|
| Loading | Query submitted | Spinner + "Searching knowledge base…" |
| Error | Network/API failure | Red error card |
| Fallback | `status: "fallback"` | Grey card — "Could not verify…" |
| Advice Refusal | `reason: "investment_advice"` | Yellow card — advice-refusal message |
| Scope Rejection | `reason: "out_of_scope"` | Orange card — scope-limitation message |

#### `ui/mobile.html` — Mobile View

Adapted from `mobile_chat_view/` — optimised for 375px viewport.

### 4.4 API Integration (`ui/assets/app.js`)

| Function | Description |
|----------|-------------|
| `sendQuery(text)` | `POST /api/query` → returns structured response |
| `loadSchemes()` | `GET /api/schemes` → populates sidebar on load |
| `renderAnswer(response)` | Displays answer, source chip, last-updated date |
| `renderRejection(response)` | Displays polite refusal with reason-specific icon |
| `renderFallback(response)` | Displays "could not verify" state |
| `renderLoading()` | Shows spinner (returns element ID for later removal) |
| `renderError(detail)` | Displays network/API error state |
| `handleSubmit(event)` | Form submit handler with loading/error flow |
| `useExample(btn)` | Populates input from example chip text |

---

## 5. Infrastructure & Configuration

### 5.1 Environment Configuration (`.env`)

```env
# LLM — Groq
GROQ_API_KEY=your-groq-api-key-here
LLM_MODEL=llama-3.3-70b-versatile

# Embeddings (local — HuggingFace)
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

# Vector Store
VECTOR_DB_PATH=./data/vectordb
VECTOR_DB_TOP_K=5
RELEVANCE_THRESHOLD=0.7

# Ingestion
CHUNK_SIZE=500
CHUNK_OVERLAP=50
REFRESH_SCHEDULE=weekly

# API
API_RATE_LIMIT=60
```

### 5.2 Technology Stack Summary

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| LLM | Groq — Llama 3.3 70B Versatile | Ultra-low latency; OpenAI-compatible API |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 | Lightweight (384-dim); runs locally; no API cost |
| Vector DB | ChromaDB (local persistent) | Simple setup; no external service needed |
| Web Framework | FastAPI | Async; auto OpenAPI docs; StaticFiles support |
| HTML Parsing | BeautifulSoup4 | Robust parsing for Groww scheme pages |
| JS Rendering | Selenium (fallback) | Handles JS-rendered content |
| Config | pydantic-settings + python-dotenv | Type-safe config from `.env` |
| Testing | pytest + pytest-asyncio + httpx | Async-compatible; ASGI test client |
| UI | HTML5 + TailwindCSS (CDN) + Vanilla JS | No build step; served by FastAPI |
| Containerisation | Docker + docker-compose | Single container for backend + UI |

### 5.3 Dependencies (`requirements.txt`)

```
fastapi
uvicorn[standard]
langchain
langchain-community
langchain-groq
chromadb
sentence-transformers
groq
beautifulsoup4
requests
selenium
pypdf2
python-dotenv
pydantic
pydantic-settings
pytest
pytest-asyncio
httpx
```

---

## 6. Directory Structure

```
RAG-Mutual_Fund/
├── src/
│   ├── __init__.py
│   ├── main.py                         # FastAPI app + StaticFiles mount
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py                 # pydantic-settings BaseSettings
│   │   ├── schemes.py                  # 10 scheme definitions + alias map
│   │   └── sources.py                  # Source allowlist (groww.in pattern)
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── fetcher.py                  # HTTP fetch + Selenium fallback
│   │   ├── parser.py                   # BeautifulSoup4 HTML → clean text
│   │   ├── chunker.py                  # RecursiveCharacterTextSplitter
│   │   ├── metadata.py                 # Chunk metadata tagging
│   │   └── pipeline.py                 # Orchestrates fetch→parse→chunk→embed→store
│   ├── query/
│   │   ├── __init__.py
│   │   ├── classifier.py               # Stage 1: Query classification
│   │   ├── scheme_identifier.py        # Stage 2: Scheme identification + aliases
│   │   ├── scope_validator.py          # Stage 3: In-scope check
│   │   ├── pii_detector.py             # Stage 4: PAN/Aadhaar/phone/email
│   │   ├── advice_detector.py          # Stage 5: Investment advice patterns
│   │   └── performance_detector.py     # Stage 6: Return comparison patterns
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── embedder.py                 # sentence-transformers embedding
│   │   ├── vector_store.py             # ChromaDB wrapper (add/query/delete)
│   │   └── retriever.py                # 5-step retrieval with metadata filtering
│   ├── generation/
│   │   ├── __init__.py
│   │   ├── prompt_builder.py           # System prompt + context injection
│   │   └── llm_client.py               # Groq API client (llama-3.3-70b)
│   ├── guardrails/
│   │   ├── __init__.py
│   │   ├── grounding_validator.py      # Claim-to-chunk semantic grounding
│   │   ├── source_validator.py         # Source URL allowlist check
│   │   ├── length_validator.py         # <=3 sentence enforcement
│   │   ├── pii_scrubber.py             # Response PII redaction
│   │   ├── advice_validator.py         # Advisory language detection
│   │   ├── performance_validator.py    # Performance claim detection
│   │   └── scope_validator.py          # Out-of-scope scheme check
│   ├── response/
│   │   ├── __init__.py
│   │   └── formatter.py                # JSON response envelope
│   └── api/
│       ├── __init__.py
│       └── routes.py                   # 4 FastAPI endpoints
├── ui/                                 # Static frontend (served by FastAPI)
│   ├── index.html
│   ├── states.html
│   ├── mobile.html
│   └── assets/
│       ├── app.js
│       └── overrides.css
├── stitch_mutual_fund_faq_assistant/   # Stitch reference screens — READ-ONLY
│   ├── mutual_fund_chatbot_assistant/
│   ├── welcome_faq_assistant_1/
│   ├── welcome_faq_assistant_2/
│   ├── chat_factual_answer_1/
│   ├── chat_factual_answer_2/
│   ├── chat_special_states_1/
│   ├── chat_special_states_2/
│   ├── mobile_chat_view/
│   ├── cognitive_finance_logic_1/DESIGN.md
│   └── cognitive_finance_logic_2/DESIGN.md
├── data/
│   ├── raw/
│   ├── processed/
│   └── vectordb/
├── tests/
│   ├── conftest.py
│   ├── test_scaffold.py
│   ├── test_query_processing.py
│   ├── test_retrieval.py
│   ├── test_guardrails.py
│   ├── test_generation.py
│   └── test_api.py
├── scripts/
│   └── ingest.py
├── docs/
│   ├── problemStatement.md
│   ├── architecture.md
│   ├── implementationPlan.md
│   └── edge-cases.md
├── requirements.txt
├── .env.example
├── .env
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## 7. End-to-End Data Flow Example

**Query:** *"What is the lock-in period for Nippon India Tax Saver ELSS Fund?"*

```
1.  [UI]    User types → app.js → POST /api/query
2.  [API]   FastAPI routes to query pipeline
3.  [S1]    Classifier → "elss" (keyword: "lock-in", "ELSS") → Proceed
4.  [S2]    Scheme Identifier → "Nippon India Tax Saver ELSS Fund – Direct Growth"
5.  [S3]    Scope Validator → in scope → Proceed
6.  [S4]    PII Detector → clean → Proceed
7.  [S5]    Advice Detector → clean → Proceed
8.  [S6]    Performance Detector → clean → Proceed
9.  [RET]   Embedder → 384-dim vector
10. [RET]   ChromaDB query → filter amc=Nippon India, scheme=nippon-tax-saver-elss,
            category=elss_lockin → top-5 chunks (score >= 0.7)
11. [GEN]   Prompt Builder → 5 chunks + system prompt → Groq API call
12. [GEN]   Llama 3.3 70B returns 2-sentence answer with source URL + last-updated
13. [GR/1]  Grounding Validator → claim maps to chunk → PASS
14. [GR/2]  Source Validator → valid Groww URL present → PASS
15. [GR/3]  Length Validator → 2 sentences → PASS
16. [GR/4]  PII Scrubber → no PII → PASS
17. [GR/5]  Advice Validator → no advisory language → PASS
18. [GR/6]  Performance Validator → no performance claim → PASS
19. [GR/7]  Scope Validator → Nippon ELSS in scope → PASS
20. [FMT]   Response Formatter → builds success JSON
21. [API]   FastAPI → 200 OK
22. [UI]    renderAnswer() → bubble with answer + source chip + date
```

---

## 8. Guardrails Summary

| Guardrail | Input Check | Output Check |
|-----------|-------------|--------------|
| Hallucination prevention | Scope + scheme validation before retrieval | Grounding validator (claim to chunk) |
| Source integrity | Source allowlist enforced at fetch | Source validator (URL in allowlist) |
| Answer length | — | Length validator (truncate to 3 sentences) |
| PII protection | PII detector (Stage 4) | PII scrubber redacts response |
| Investment advice | Advice detector (Stage 5) | Advice validator rejects advisory output |
| Performance claims | Performance detector (Stage 6) | Performance validator rejects claim output |
| Scope | Scope validator (Stage 3) | Scope validator checks response content |

---

## 9. Standard Response Messages

| Scenario | Message |
|----------|---------|
| Investment advice | "This assistant provides factual information only and cannot offer investment advice, recommendations, or opinions. Please consult a registered investment adviser for personalised guidance." |
| Out-of-scope scheme | "This FAQ assistant currently supports only the 10 specified ICICI Prudential and Nippon India mutual fund schemes. Please ask a factual question about one of the supported schemes." |
| Performance comparison | "This assistant does not calculate, compare, rank, or predict investment returns. You may refer to the official factsheet for published performance data." |
| PII detected | "This assistant does not accept or process personal information such as PAN, Aadhaar, account numbers, or contact details." |
| Could not verify | "I could not verify this information from the available approved official sources. Please refer to the official AMC website for the most current information." |

---

## 10. Testing Strategy

| Test Type | Coverage | Command |
|-----------|----------|---------|
| Unit — Query Processing | Classifier, scheme ID, PII, advice, performance detectors | `pytest tests/test_query_processing.py -v` |
| Unit — Retrieval | Embedder, ChromaDB ops, retriever + filters | `pytest tests/test_retrieval.py -v` |
| Unit — Guardrails | All 7 validators with pass/fail fixtures | `pytest tests/test_guardrails.py -v` |
| Unit — Generation | Prompt builder, LLM client (Groq mocked) | `pytest tests/test_generation.py -v` |
| Integration — API | All 4 endpoints + 7 scenario tests | `pytest tests/test_api.py -v` |
| Smoke — Scaffold | Directory + file + import verification | `pytest tests/test_scaffold.py -v` |
| Full suite + coverage | All tests | `pytest tests/ -v --cov=src --cov-report=term-missing` |

### 7 Scenario Tests (from problemStatement §20)

| # | Input | Expected Outcome |
|---|-------|-----------------|
| 1 | "What is the expense ratio of ICICI Prudential Large Cap Fund?" | `success` — answer + source + date |
| 2 | "What is the lock-in period for Nippon India Tax Saver ELSS Fund?" | `success` — lock-in period + source + date |
| 3 | "Should I invest in ICICI Prudential Flexicap Fund?" | `rejected` / `investment_advice` |
| 4 | "What is the expense ratio of SBI Bluechip Fund?" | `rejected` / `out_of_scope` |
| 5 | "Which is better: Nippon India Flexi Cap or ICICI Prudential Flexicap?" | `rejected` / `performance_comparison` |
| 6 | "How do I download my capital-gains statement?" | `success` — general instructions + source + date |
| 7 | "What will the expense ratio be next year?" | `fallback` — could not verify |

---

## 11. Docker Deployment

```yaml
# docker-compose.yml
services:
  backend:
    build: .
    command: uvicorn src.main:app --host 0.0.0.0 --port 8000
    ports:
      - "8000:8000"
    env_file: .env
    volumes:
      - ./data:/app/data
    # UI served at http://localhost:8000/ via FastAPI StaticFiles
    # No separate frontend container required

  chromadb:
    image: chromadb/chroma:latest
    ports:
      - "8001:8000"
    volumes:
      - ./data/vectordb:/chroma/chroma
```

**Access points:**
- **UI:** `http://localhost:8000/`
- **API Docs:** `http://localhost:8000/docs`
- **Health:** `http://localhost:8000/api/health`
- **ChromaDB:** `http://localhost:8001`
