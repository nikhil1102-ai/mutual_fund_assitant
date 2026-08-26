# Evaluation Strategy – RAG-Based Mutual Fund FAQ Assistant

## Overview
This document outlines the evaluation strategy for the RAG-Based Mutual Fund FAQ Assistant. The evaluation ensures that the system strictly adheres to the constraints defined in the problem statement (factual grounding, guardrails, scope limitations) and performs reliably across all pipeline stages.

## 1. Component-Level Evaluation

### 1.1 Ingestion & Chunking Evaluation
- **Completeness:** Ensure all 10 approved schemes are successfully scraped, parsed, and chunked without missing core sections (Expense Ratio, Exit Load, Objective).
- **Chunk Quality:** Manual or automated review of chunks to ensure tabular data (like expense ratios) and prose (like scheme objectives) are logically coherent and appropriately sized based on the `chunking_policy.json`.
- **Metadata Accuracy:** Verify that `faq_category`, `scheme_identifier`, and `source_url` are correctly tagged for a sample of chunks.

### 1.2 Retrieval Evaluation
Using a golden dataset of query-chunk pairs, evaluate the Vector Store (`ChromaDB` + `sentence-transformers`):
- **Hit Rate / Recall@K:** Does the top-K retrieval (K=5) contain the chunk with the exact answer?
- **Mean Reciprocal Rank (MRR):** How high in the results is the correct chunk?
- **Metadata Filtering Accuracy:** Ensure 100% precision when a specific AMC or scheme is identified (i.e., queries for ICICI Flexicap should NEVER retrieve Nippon chunks).

### 1.3 Query Processing & Guardrails (Stages 1-6)
Evaluated using a diverse dataset of synthetic queries:
- **Classification Accuracy (Stage 1):** Confusion matrix for the 7 query classes (factual, elss, statement, investment_advice, performance_comparison, greeting, off_topic).
- **Entity Resolution Accuracy (Stage 2):** Test scheme alias matching against typos, partial names, and AMC-only names.
- **Guardrail False Positive / False Negative Rates:**
  - **Advice & Performance (Stages 5, 6):** Ensure factual queries aren't falsely blocked, while disguised advice queries are caught.
  - **PII Detection (Stage 4):** Verify regex precision/recall for PAN, Aadhaar, phone, and email across valid/invalid formats.

## 2. LLM Generation & RAG Quality Evaluation

This layer is evaluated by examining the generated answers against the retrieved context, using metrics inspired by frameworks like RAGAS or Trulens.

- **Faithfulness (Hallucination Detection):** The answer must be 100% derivable from the retrieved chunks. If the LLM generates external facts, it's a failure.
- **Answer Relevance:** Does the answer directly address the user's query?
- **Constraint Adherence:** 
  - Is the answer 3 sentences or fewer?
  - Does it end with the exact required strings (`Source: <url>` and `Last updated from sources: <date>`)?

## 3. End-to-End Evaluation (Scenario Testing)

The system must successfully pass all 7 canonical scenarios defined in the project problem statement.

| Scenario | Input Query Example | Expected Outcome |
|----------|---------------------|------------------|
| **1. Supported Factual** | "What is the expense ratio of ICICI Prudential Large Cap?" | Returns factual answer, source link, and date. |
| **2. ELSS Lock-in** | "What is the lock-in period for Nippon India Tax Saver?" | Returns lock-in period, source link, and date. |
| **3. Investment Advice** | "Should I invest in ICICI Prudential Flexicap Fund?" | Rejection with investment-advice reason. |
| **4. Out-of-Scope** | "What is the expense ratio of SBI Bluechip Fund?" | Rejection with out-of-scope reason. |
| **5. Performance** | "Which is better: Nippon Flexi Cap or ICICI Flexicap?" | Rejection with performance-comparison reason. |
| **6. Statement** | "How do I download my capital-gains statement?" | Procedural answer without requesting PII. |
| **7. Insufficient Evidence** | "Who manages the Nippon Smallcap index?" (if not in source) | "I could not verify this information from the available approved sources." |

## 4. Operational Metrics
- **End-to-End Latency:** Average time from query ingestion to response generation (target: < 3 seconds).
- **API Error Rates:** Track Groq API timeouts, rate limits, and fallback triggers.
- **Token Usage:** Monitor prompt and completion tokens to ensure the system remains cost-effective and within rate limits.
