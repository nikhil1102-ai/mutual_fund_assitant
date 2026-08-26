# RAG-Based Mutual Fund FAQ Assistant

A small, controlled, facts-only Retrieval-Augmented Generation (RAG) assistant for 10 specifically identified mutual fund schemes from ICICI Prudential and Nippon India Mutual Funds.

## 1. Setup Instructions

### Prerequisites
- Python 3.11+
- Docker and Docker Compose (optional, for deployment)
- A Groq API Key

### Installation

1. Clone the repository and navigate to the project directory:
   ```bash
   cd RAG-Mutual_Fund
   ```
2. Create and activate a virtual environment (optional but recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure environment variables:
   Copy `.env.example` to `.env` and add your Groq API Key:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `GROQ_API_KEY=your_actual_key_here`.

### Running the Application

**Option A: Local Development**
1. Ingest the scheme data into the vector database:
   ```bash
   python scripts/ingest.py --all
   ```
2. Start the FastAPI development server:
   ```bash
   uvicorn src.main:app --reload --port 8000
   ```
3. Open `http://localhost:8000/` in your browser.

**Option B: Docker Deployment**
Run the full application stack (including ChromaDB) using Docker Compose:
```bash
docker compose up --build
```
The application will be accessible at `http://localhost:8000/`.

### Testing
To run the automated tests:
```bash
pytest tests/ -v
```
To run integration tests (requires real API key and populated ChromaDB):
```bash
pytest tests/test_api.py -v -m integration
```

## 2. Selected AMCs and Schemes

The assistant is strictly constrained to the following 10 predefined mutual fund schemes. Schemes outside this list are intentionally out of scope and the assistant will not answer questions about them.

### ICICI Prudential Mutual Fund
1. ICICI Prudential Nifty LargeMidcap 250 Index Fund – Direct Growth
2. ICICI Prudential Balanced Hybrid Fund – Direct Growth
3. ICICI Prudential Large Cap Fund – Direct Growth
4. ICICI Prudential Flexicap Fund – Direct Growth
5. ICICI Prudential Multicap Fund – Direct Growth

### Nippon India Mutual Fund
6. Nippon India Nifty 500 Momentum 50 Index Fund – Direct Growth
7. Nippon India Large Cap Fund – Direct Growth
8. Nippon India Flexi Cap Fund – Direct Growth
9. Nippon India Tax Saver ELSS Fund – Direct Growth
10. Nippon India Nifty Smallcap 250 Index Fund – Direct Growth

## 3. Architecture Overview

This project implements a robust RAG architecture designed to prioritize factual grounding and safety. For more details, see `docs/architecture.md`.

- **User Query**: Processed through a 6-stage validation pipeline.
- **Query Pipeline**: Classifies intent, identifies the scheme, validates scope, checks for Personally Identifiable Information (PII), and blocks investment-advice or performance-comparison questions before any retrieval happens.
- **RAG Retrieval Layer**: Converts the query to embeddings and performs a vector search in ChromaDB. The search is strictly filtered by scheme metadata and FAQ category to ensure relevance.
- **LLM-Based Generation**: Groq LLM generates a concise, <=3 sentence response using *only* the retrieved context. The LLM is instructed not to rely on pretrained knowledge.
- **Guardrail Validation Layer**: Validates the LLM's response. It ensures semantic grounding (cosine similarity >= 0.7), enforces the 3-sentence limit, injects the correct source URL, scrubs any hallucinated PII, and double-checks for advice or performance claims.
- **Response**: The user receives a JSON response containing the answer, a verifiable source link, and the date the source was last updated.

## 4. Source Policy

A fundamental requirement of this assistant is that it uses **only official public sources** for answering questions. 

- **Approved Sources**: Information is retrieved and indexed from explicitly allowlisted sources such as official AMC websites, factsheets, and scheme documents.
- **Reference URLs**: The third-party Groww URLs provided in the codebase are used for **scheme identification and reference purposes only**. They are not treated as authoritative answer sources unless explicitly approved and scraped.
- **Source Citations**: Every factual response provides exactly one clear source link directing the user to the origin of the information.

## 5. Known Limitations

- **Restricted Scope**: Only the 10 predefined schemes listed above are supported. 
- **Source Dependency**: The assistant depends entirely on the availability and freshness of the approved official sources.
- **Data Freshness**: Information may not reflect a recent change (e.g., updated expense ratios) until the data ingestion pipeline (`scripts/ingest.py`) is run again to refresh the vector index.
- **No Investment Advice**: The assistant cannot provide personalized investment advice, recommendations, or opinions.
- **No Account Access**: The assistant cannot process account-specific requests or retrieve user-specific statements. Statement-related queries are limited to general procedural guidance.
- **No PII**: PII such as PAN, Aadhaar, account/folio numbers, OTPs, email addresses, and phone numbers are not accepted, processed, or stored.
- **No Performance Claims**: The assistant does not calculate, compare, rank, or predict investment returns.
- **Strict Grounding**: If the requested information cannot be verified from an approved official source within the vector database, the assistant will return a fallback "could not verify" response rather than hallucinating an answer.
