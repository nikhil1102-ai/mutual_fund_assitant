# Edge Cases and Handling Strategy – RAG-Based Mutual Fund FAQ Assistant

## Overview
This document outlines the known edge cases for the RAG-Based Mutual Fund FAQ Assistant and describes the implementation strategies to handle them gracefully. These edge cases are derived from the project's strict requirements regarding scope, advice prevention, PII scrubbing, and factual grounding.

## 1. Query Scope and Identification Edge Cases

### 1.1 Out-of-Scope Schemes
**Scenario:** User asks about a mutual fund not in the approved 10-scheme registry (e.g., "What is the expense ratio of SBI Bluechip?").
**Handling:** Stage 3 (`scope_validator.py`) detects that the resolved scheme is not in the registry and immediately rejects the query with an `out_of_scope` reason. No external retrieval or LLM call is made.

### 1.2 Ambiguous or Missing Scheme Name
**Scenario:** User asks a factual question without specifying a scheme (e.g., "What is the exit load?").
**Handling:**
- The `scheme_identifier.py` attempts to find a match. If none is found, the query cannot be fulfilled.
- **Exception:** General procedural queries (like "How to download capital gains statement") do not require a scheme match and are allowed to proceed.
- If a scheme is required but missing, the system should prompt the user to specify one of the 10 supported schemes.

### 1.3 Multiple Schemes Mentioned
**Scenario:** User mentions two supported schemes in one query (e.g., "Compare expense ratio of ICICI Flexicap and Nippon Large Cap").
**Handling:**
- Stage 6 (`performance_detector.py`) will likely flag the comparison intent and reject it.
- If no comparison keyword is used but multiple schemes exist, the `scheme_identifier.py` will pick the first high-confidence match, or the query may be rejected as ambiguous.

### 1.4 Misspellings and Aliases
**Scenario:** User uses a colloquial name or misspells a fund (e.g., "ICICI Pru Largmidcap").
**Handling:** `scheme_identifier.py` uses a defined alias map and fuzzy matching (`difflib.SequenceMatcher` with a 0.75 confidence threshold) to resolve the entity correctly.

## 2. Intent and Content Policy Edge Cases

### 2.1 Disguised Advisory Queries
**Scenario:** User disguises an advice query as a factual one (e.g., "Is the expense ratio of ICICI Flexicap low enough for me to buy it?").
**Handling:** Stage 5 (`advice_detector.py`) uses regex patterns to block advisory language ("buy", "recommend"). The LLM prompt also strictly instructs the model not to provide advice, and Validator 5 (`advice_validator.py`) scrubs any generated advisory language.

### 2.2 Performance Prediction and Comparison
**Scenario:** User asks for predictions or rankings (e.g., "Will Nippon ELSS give 15% return?").
**Handling:** Stage 6 (`performance_detector.py`) blocks prediction keywords. Validator 6 (`performance_validator.py`) ensures the final response contains no performance claims.

### 2.3 PII Injection
**Scenario:** User includes sensitive data in their query (e.g., "My PAN is ABCDE1234F, what is the exit load?").
**Handling:** Stage 4 (`pii_detector.py`) scans for regex patterns matching PAN, Aadhaar, phone, email, and folio numbers. If detected, the query is rejected immediately with a `pii_detected` reason.

## 3. Retrieval and Grounding Edge Cases

### 3.1 Information Not Found in Source
**Scenario:** User asks a valid factual question about a supported scheme, but the official source does not contain the answer (e.g., "Who is the fund manager for ICICI Flexicap?").
**Handling:**
- If the vector search returns chunks but they don't contain the answer, the LLM prompt's STRICT RULES force the model to output: "I could not verify this information from the available approved sources."
- The UI displays the fallback response.

### 3.2 Low Confidence Retrieval
**Scenario:** Vector store returns chunks, but their relevance score is below the 0.7 threshold.
**Handling:** The Retriever discards these chunks. If no chunks pass the threshold, the system triggers a fallback response without calling the LLM.

### 3.3 LLM Hallucination Attempt
**Scenario:** The LLM attempts to use its pretrained knowledge to answer a question not covered by the chunks.
**Handling:** Validator 1 (`grounding_validator.py`) checks the semantic similarity of the LLM's answer against the provided chunks. If the similarity is low (< 0.7), the answer is deemed ungrounded and is replaced with a fallback message.

## 4. System and Integration Edge Cases

### 4.1 Missing Source URL in LLM Output
**Scenario:** The LLM generates a valid answer but forgets to append the source URL.
**Handling:** Validator 2 (`source_validator.py`) detects the absence of the Groww URL and automatically attaches the `source_url` from the top-ranked chunk's metadata.

### 4.2 Overly Long Responses
**Scenario:** The LLM generates a verbose answer exceeding 3 sentences.
**Handling:** Validator 3 (`length_validator.py`) splits the text, truncates it to the first 3 sentences, and re-appends the source and date lines.

### 4.3 Third-Party API Failures
**Scenario:** The Groq API is down, rate-limited, or times out.
**Handling:** `GroqLLMClient` catches `APIError`, `RateLimitError`, and `APIConnectionError` and raises a custom `LLMGenerationError`. The API layer (`routes.py`) catches this and returns a graceful fallback/error response to the UI.

### 4.4 Ingestion Failures
**Scenario:** A source page changes its DOM structure, causing the parser to fail.
**Handling:** The ingestion script will fail safely for that scheme and leave the existing (older) data in the vector store so the system remains operational, while logging an error for administrators to fix the parser.
