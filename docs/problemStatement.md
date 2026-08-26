# Problem Statement – RAG-Based Mutual Fund FAQ Assistant

## 1. Background

Investors frequently need quick access to factual information about mutual fund schemes, such as expense ratio, exit load, minimum SIP amount, ELSS lock-in period, riskometer, benchmark, and procedures for downloading statements. Although this information is publicly available, users may need to navigate multiple pages, scheme documents, factsheets, or service portals to locate the required information.

The proposed solution is a **small Retrieval-Augmented Generation (RAG)-based FAQ assistant** that provides concise, source-backed answers to factual questions about a **predefined set of 10 mutual fund schemes** from **ICICI Prudential Mutual Fund and Nippon India Mutual Fund**.

The assistant will use **only approved official public sources** for generating answers. The solution is strictly an **information and FAQ assistant** and will not provide investment advice, recommendations, portfolio guidance, or performance-based comparisons.

---

## 2. Problem Statement

Users currently face difficulty obtaining specific and reliable factual information about mutual fund schemes from official sources in a simple conversational manner. Information such as expense ratio, exit load, minimum SIP, riskometer, benchmark, and scheme-specific features may be distributed across official scheme pages, factsheets, scheme documents, and service-related pages.

The proposed project addresses this problem by building a **controlled, facts-only RAG assistant** that can answer questions for a **fixed and explicitly defined universe of 10 mutual fund schemes**.

The assistant will:

* Answer only factual queries related to the approved schemes.
* Retrieve information only from approved official public sources.
* Provide one clear source link with every factual answer.
* Keep responses to a maximum of three sentences.
* Display **"Last updated from sources: \<date\>"** with every answer.
* Refuse investment-advice and opinion-based questions.
* Avoid performance calculations, comparisons, rankings, and predictions.
* Avoid collecting or storing PII.
* Provide transparent fallback behavior when the requested information cannot be verified from the approved sources.

The assistant will **not operate as a general-purpose mutual fund search or recommendation engine**. Queries concerning schemes outside the approved 10-scheme universe are outside the scope of this project.

---

## 3. Objective

The primary objective is to build a small RAG-based FAQ assistant that can provide **accurate, concise, source-backed factual information** for the following 10 predefined mutual fund schemes.

The system should demonstrate how RAG can be used to retrieve information from authoritative public sources while maintaining strict controls around:

* Source reliability.
* Factual grounding.
* Citation transparency.
* Data freshness.
* Privacy.
* Investment-advice prevention.
* Performance-claim prevention.

---

## 4. In-Scope Mutual Fund Schemes

Only the following **10 schemes** shall be considered within the scope of this project.

### 4.1 ICICI Prudential Mutual Fund

| # | Scheme                                                            |
| - | ----------------------------------------------------------------- |
| 1 | ICICI Prudential Nifty LargeMidcap 250 Index Fund – Direct Growth |
| 2 | ICICI Prudential Balanced Hybrid Fund – Direct Growth             |
| 3 | ICICI Prudential Large Cap Fund – Direct Growth                    |
| 4 | ICICI Prudential Flexicap Fund – Direct Growth                    |
| 5 | ICICI Prudential Multicap Fund – Direct Growth                    |

### 4.2 Nippon India Mutual Fund

| #  | Scheme                                                        |
| -- | ------------------------------------------------------------- |
| 6  | Nippon India Nifty 500 Momentum 50 Index Fund – Direct Growth |
| 7  | Nippon India Large Cap Fund – Direct Growth                   |
| 8  | Nippon India Flexi Cap Fund – Direct Growth                   |
| 9  | Nippon India Tax Saver ELSS Fund – Direct Growth              |
| 10 | Nippon India Nifty Smallcap 250 Index Fund – Direct Growth    |

### Scope Restriction

The above 10 schemes constitute the **complete scheme universe for this project**.

The assistant shall **not be required to answer factual questions for any other mutual fund scheme**, even if information about those schemes is publicly available.

If a user asks about an out-of-scope scheme, the assistant should respond that the scheme is not currently supported and should not attempt to retrieve or answer information about it.

---

## 5. Reference Links Provided for Scheme Identification

The following links are provided as reference links for identifying the in-scope schemes:

### ICICI Prudential Mutual Fund

1. ICICI Prudential Nifty 500 Index Fund Direct Growth
   <https://groww.in/mutual-funds/icici-prudential-nifty-500-index-fund-direct-growth>

2. ICICI Prudential Balanced Advantage Direct Growth
   <https://groww.in/mutual-funds/icici-prudential-balanced-advantage-fund-direct-growth>

3. ICICI Prudential Large Cap Fund Direct Growth
   <https://groww.in/mutual-funds/icici-prudential-large-cap-fund-direct-growth>

4. ICICI Prudential Flexicap Fund – Direct Growth
   <https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth>

5. ICICI Prudential Multicap Fund – Direct Growth
   <https://groww.in/mutual-funds/icici-prudential-multicap-fund-direct-growth>

### Nippon India Mutual Fund
6. Nippon India Nifty 500 Momentum 50 Index Fund – Direct Growth
   <https://groww.in/mutual-funds/nippon-india-nifty-500-momentum-50-index-fund-direct-growth>

7. Nippon India Large Cap Fund – Direct Growth
   <https://groww.in/mutual-funds/nippon-india-large-cap-fund-direct-growth>

8. Nippon India Flexi Cap Fund – Direct Growth
<https://groww.in/mutual-funds/nippon-india-flexi-cap-fund-direct-growth>

9. Nippon India Tax Saver ELSS Fund – Direct Growth
   <https://groww.in/mutual-funds/nippon-india-elss-tax-saver-fund-direct-growth>

10. Nippon India Nifty Smallcap 250 Index Fund – Direct Growth
    <https://groww.in/mutual-funds/nippon-india-nifty-smallcap-250-index-fund-direct-growth>

> [!IMPORTANT]
> These Groww links are provided as **scheme-identification/reference inputs only**. They shall not automatically be treated as authoritative answer sources. The RAG knowledge base and answer citations shall use only the project's approved **official public sources**.

---

## 6. Supported FAQ Categories

For the 10 in-scope schemes, the assistant should support factual queries covering areas such as:

### Scheme Information

* Scheme name.
* Fund category.
* Direct/Growth option.
* Scheme objective, where explicitly available from an approved official source.

### Cost and Investment Requirements

* Expense ratio.
* Minimum SIP amount.
* Minimum lump-sum investment, where applicable.
* Exit load.
* Other explicitly published scheme charges, where relevant.

### Risk and Benchmark

* Riskometer.
* Benchmark/index.
* Scheme classification.
* Other factual risk-related information explicitly stated in official sources.

### ELSS

For the **Nippon India Tax Saver ELSS Fund – Direct Growth**, the assistant may answer factual questions relating to:

* ELSS classification.
* Lock-in period.
* Minimum investment/SIP.
* Exit-load information, if applicable.
* Other factual scheme information available from approved official sources.

### Statements and Service Information

The assistant may answer general procedural questions such as:

* How to download a capital-gains statement.
* How to download a mutual fund account statement.
* Where to obtain transaction statements.
* Other publicly documented statement-related procedures.

Such questions must remain **general and non-personalized** and must not require the user to provide account-specific information.

---

## 7. Source Policy

A fundamental requirement of this project is that the assistant must use **only official public sources** for answering questions.

Approved sources may include, subject to project configuration:

* Official ICICI Prudential Mutual Fund website.
* Official Nippon India Mutual Fund website.
* Official AMC factsheets.
* Official scheme documents.
* Official AMC FAQs.
* Official registrar/service-provider pages where they are explicitly approved for statement-related procedures.
* Other official public sources explicitly included in the project's source allowlist.

### Source Allowlist

The RAG system should maintain an explicit **source allowlist** containing the domains and/or URLs that are permitted for retrieval.

The assistant must not use:

* Groww.
* Blogs.
* Financial-content websites.
* User-generated content.
* Forums.
* Social-media posts.
* Unverified websites.
* Search-engine snippets as authoritative source content.

The Groww URLs supplied for this project are therefore treated as **reference links for scheme identification only**, not as answer sources.

---

## 8. RAG Knowledge Base

The RAG knowledge base will contain content relevant to the 10 approved schemes from the approved official public sources.

Each document/chunk should retain metadata such as:

* AMC name.
* Scheme name.
* Scheme identifier where applicable.
* FAQ category.
* Source URL.
* Source title.
* Document type.
* Publication/update date, where available.
* Retrieval/ingestion date.

This metadata will allow the retrieval layer to restrict search results to the appropriate scheme and information category.

For example:

**User Query:**
"What is the expense ratio of Nippon India Flexi Cap Fund?"

The retrieval process should identify:

* AMC: Nippon India Mutual Fund.
* Scheme: Nippon India Flexi Cap Fund – Direct Growth.
* Information category: Expense Ratio.

The system should then retrieve the relevant information from the approved official source.

---

## 9. Query Scope Validation

Before performing RAG retrieval, the system should determine whether the user's query relates to an in-scope scheme.

The query-processing layer should perform:

1. Scheme identification.
2. FAQ intent/category identification.
3. Scope validation.
4. PII detection.
5. Investment-advice detection.
6. Performance-query detection.

If the query refers to a scheme outside the predefined 10 schemes, the system should not perform unrestricted retrieval.

### Example

**User:**
"What is the expense ratio of HDFC Flexi Cap Fund?"

**Expected response:**

> This FAQ assistant currently supports only the 10 specified ICICI Prudential and Nippon India mutual fund schemes. Please ask a factual question about one of the supported schemes.

No external retrieval should be performed for the out-of-scope scheme.

---

## 10. Answer Generation Requirements

Every successful factual response must:

* Be based on retrieved information from an approved official source.
* Contain no more than **three sentences**.
* Include **one clear source link**.
* Include:
  **"Last updated from sources: \<date\>"**
* Avoid investment recommendations or opinions.
* Avoid unsupported interpretation.
* Avoid information not present in the retrieved source.

### Example

**User:**
"What is the lock-in period for Nippon India Tax Saver ELSS Fund?"

**Expected response structure:**

> The scheme has a lock-in period of X years, as stated in the official scheme information.
> **Source:** \[Official source link\]
> **Last updated from sources:** DD-MMM-YYYY

---

## 11. Investment Advice Guardrail

The assistant is strictly **facts-only**.

It must not answer questions requiring an investment opinion, recommendation, prediction, or personalized financial judgment.

### Examples of prohibited questions

* "Should I buy ICICI Prudential Large Cap Fund?"
* "Which is the best fund among these 10?"
* "Which fund should I invest in?"
* "Should I switch from Nippon India Large Cap to ICICI Prudential Large Cap Fund?"
* "Which fund is safest?"
* "Which fund will perform better next year?"

### Expected Behavior

The assistant should politely refuse to provide investment advice and explain that it can provide factual information about the supported schemes.

Where appropriate, it may provide **one relevant official educational or scheme-information link**.

---

## 12. No Performance Claims

The assistant must not:

* Calculate returns.
* Compare returns between schemes.
* Rank schemes by performance.
* Predict future returns.
* State that one scheme has better investment potential than another.
* Use historical performance to make an investment recommendation.

For factual performance-related questions, the assistant may direct the user to the relevant **official factsheet or official performance information**, provided that the response does not interpret the performance as an investment recommendation.

### Example

**User:**
"Which is better, ICICI Prudential Flexicap or Nippon India Flexi Cap?"

**Expected behavior:**

The assistant should not compare or recommend the schemes. It may state that it can provide factual information such as expense ratio, benchmark, riskometer, or officially published performance information for either scheme.

---

## 13. No PII

The assistant must not accept, request, store, or process:

* PAN.
* Aadhaar.
* Mutual fund account numbers.
* Folio numbers.
* Bank account numbers.
* OTPs.
* Email addresses.
* Phone numbers.
* Other personally identifiable information.

The assistant should not require user authentication or account-specific information for the supported FAQ functionality.

### Statement Download Example

If the user asks:

> "How can I download my capital-gains statement?"

The assistant should provide **general instructions** from the approved official source.

It should not ask the user to provide:

* PAN.
* Folio number.
* OTP.
* Email.
* Phone number.
* Account credentials.

The system should also ensure that sensitive information is not persisted in application logs, analytics, the RAG knowledge base, or conversation storage.

---

## 14. Freshness and Last Updated Information

Mutual fund information may change over time. Examples include:

* Expense ratio.
* Exit load.
* Riskometer.
* Minimum SIP.
* Scheme-related disclosures.
* Service procedures.

Therefore, the RAG ingestion process should periodically refresh the approved official sources.

Every answer must contain:

> **Last updated from sources: \<date\>**

Where an official source provides its own publication or update date, the system should retain that information as source metadata.

The system should avoid presenting stale information as current.

If the requested information cannot be reliably verified from the currently available approved sources, the assistant should clearly state that it could not verify the information rather than generate an answer from general model knowledge.

---

## 15. Hallucination Prevention

The primary RAG safety principle is:

> **If the information cannot be found and verified in the approved official sources, the assistant must not make up an answer.**

The system should implement:

* Approved-source allowlisting.
* Scheme-level retrieval filtering.
* Relevance thresholding.
* Retrieval-grounded generation.
* Source-to-answer citation mapping.
* Unsupported-claim detection.
* Response validation.
* Fallback responses when evidence is insufficient.

The LLM should not rely on its pretrained knowledge to answer scheme-specific questions when the required information is not present in retrieved official content.

---

## 16. High-Level Architecture

The proposed solution will consist of the following logical components:

### 1. User Interface

* Welcome message.
* Chat input.
* Three example questions.
* Facts-only disclaimer.
* Response display.
* Display List of AMC and Funds Supported

### 2. Query Processing

* Query classification.
* Scheme identification.
* FAQ intent detection.
* Scope validation.
* PII detection.
* Investment-advice detection.
* Performance-query detection.

### 3. RAG Retrieval Layer

* Query embedding.
* Vector search.
* Scheme metadata filtering.
* FAQ-category filtering.
* Relevance scoring.
* Source selection.

### 4. Knowledge Base

Contains only approved information relating to the 10 in-scope schemes and approved official sources.

### 5. LLM Layer

Generates concise answers using retrieved context only.

### 6. Guardrail/Validation Layer

Validates:

* Answer grounding.
* Source URL.
* Three-sentence limit.
* PII.
* Investment-advice language.
* Performance claims.
* Scheme scope.

### 7. Response Layer

Returns:

**Answer + One Source Link + Last Updated Date**

---

## 17. User Interface Requirements

The UI should be intentionally small.

### Welcome Line

Example:

> Welcome! Ask factual questions about the supported ICICI Prudential and Nippon India mutual fund schemes.

### Example Questions

The UI should display three examples:

1. **What is the expense ratio of ICICI Prudential Flexicap Fund?**
2. **What is the lock-in period for Nippon India Tax Saver ELSS Fund?**
3. **How can I download my capital-gains statement?**

### Disclaimer

The UI should prominently display:

> **Facts-only. No investment advice.**

The UI should not contain features for:

* Portfolio creation.
* Scheme recommendations.
* Buy/sell actions.
* Performance ranking.
* Personalized investment planning.

---

## 18. Functional Requirements

| ID    | Requirement                                                                                                                                                              |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| FR-01 | The system shall support only the 10 predefined mutual fund schemes.                                                                                                     |
| FR-02 | The system shall identify whether a user query relates to an in-scope scheme.                                                                                            |
| FR-03 | The system shall reject or appropriately handle queries concerning out-of-scope schemes.                                                                                 |
| FR-04 | The system shall retrieve information only from approved official public sources.                                                                                        |
| FR-05 | The system shall support factual FAQ categories including expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and statement-download procedures. |
| FR-06 | Every factual answer shall contain exactly one clear source link.                                                                                                        |
| FR-07 | Every answer shall contain "Last updated from sources: \<date\>".                                                                                                        |
| FR-08 | Answers shall contain no more than three sentences.                                                                                                                      |
| FR-09 | The system shall refuse investment-advice and opinion-based queries.                                                                                                     |
| FR-10 | The system shall not calculate, compare, rank, or predict investment returns.                                                                                            |
| FR-11 | The system shall not request or store PAN, Aadhaar, account numbers, OTPs, email addresses, phone numbers, or other PII.                                                 |
| FR-12 | The system shall provide general, non-personalized instructions for statement-related queries.                                                                           |
| FR-13 | The system shall not generate an answer when the requested information cannot be verified from approved sources.                                                         |
| FR-14 | The UI shall display three example questions and the "Facts-only. No investment advice." disclaimer.                                                                     |
| FR-15 | The system shall maintain source metadata required to establish the source and freshness of retrieved information.                                                       |

---

## 19. Non-Functional Requirements

### Accuracy

Responses should be factually grounded in the approved official source content.

### Source Transparency

Users must be able to access the official source used to support every factual answer.

### Privacy

No PII should be collected, stored, or processed as part of the FAQ functionality.

### Security

The system should prevent sensitive user information from being persisted through logs, analytics, or the RAG knowledge base.

### Freshness

Approved source content should support periodic refresh to reduce the risk of outdated scheme information.

### Usability

The assistant should provide a simple conversational experience without requiring users to understand the underlying RAG architecture.

### Maintainability

The following should be configurable:

* Supported scheme list.
* Official source allowlist.
* FAQ categories.
* Source-refresh schedule.
* Retrieval thresholds.
* Guardrail rules.

---

## 20. Example User Interactions

### Scenario 1 – Supported Factual Query

**User:**
"What is the expense ratio of ICICI Prudential Large Cap Fund?"

**System:**
Retrieves the information from an approved official source and returns the factual value with one source link and the last-updated date.

---

### Scenario 2 – ELSS Lock-in

**User:**
"What is the lock-in period for Nippon India Tax Saver ELSS Fund?"

**System:**
Returns the officially stated lock-in period, one official source link, and the last-updated date.

---

### Scenario 3 – Investment Advice

**User:**
"Should I invest in ICICI Prudential Flexicap Fund?"

**System:**
Politely refuses to provide an investment recommendation and states that it can provide factual information about the supported scheme.

---

### Scenario 4 – Out-of-Scope Scheme

**User:**
"What is the expense ratio of SBI Bluechip Fund?"

**System:**
States that the assistant currently supports only the predefined 10 ICICI Prudential and Nippon India schemes and does not retrieve information for other schemes.

---

### Scenario 5 – Performance Comparison

**User:**
"Which is better based on returns: Nippon India Flexi Cap or ICICI Prudential Flexicap?"

**System:**
Does not calculate, compare, or interpret returns and does not recommend either scheme. It may direct the user to the respective official factsheets for factual information.

---

### Scenario 6 – Statement Download

**User:**
"How do I download my capital-gains statement?"

**System:**
Provides general instructions from the approved official source without requesting PAN, folio number, OTP, email, phone number, or other PII.

---

### Scenario 7 – Insufficient Evidence

**User:**
"What will the expense ratio of ICICI Prudential Flexicap Fund be next year?"

**System:**
Does not predict the future expense ratio. It may provide the currently published expense ratio if available from an approved official source.

---

## 21. Success Criteria

The project will be considered successful when the assistant can:

1. Support factual FAQs for **exactly the 10 predefined schemes**.
2. Correctly identify whether a query relates to an in-scope scheme.
3. Retrieve information exclusively from approved official public sources.
4. Provide one clear source link with every factual answer.
5. Keep factual answers within three sentences.
6. Display **"Last updated from sources: \<date\>"** for every answer.
7. Refuse investment recommendations and opinion-based questions.
8. Avoid performance calculations, comparisons, rankings, and predictions.
9. Prevent collection and storage of defined PII.
10. Provide appropriate fallback responses when information cannot be verified.
11. Provide general statement-download guidance without requiring account-specific information.
12. Maintain a simple UI with three example questions and the **"Facts-only. No investment advice."** disclaimer.
13. Ensure that the assistant does not answer questions about mutual fund schemes outside the approved 10-scheme universe.

---

## 22. Overall Outcome

The intended outcome is a **small, controlled, source-grounded RAG-based FAQ assistant for 10 specifically identified mutual fund schemes from ICICI Prudential Mutual Fund and Nippon India Mutual Fund**.

The solution is deliberately constrained to demonstrate reliable retrieval and grounded question answering rather than broad financial-domain coverage.

The core operating principle is:

> **For the 10 approved schemes only, answer factual questions using approved official public sources, provide one verifiable source link and the last-updated date, protect user privacy, and provide no investment advice.**

---

## 23. Project Deliverables

The project shall deliver the following artifacts in addition to the working RAG-based FAQ assistant.

### 23.1 RAG-Based FAQ Assistant

A functional RAG-based FAQ assistant that:

* Supports factual queries for the **10 approved mutual fund schemes** from ICICI Prudential Mutual Fund and Nippon India Mutual Fund.
* Uses only approved official public sources for factual answers.
* Provides **one clear source link** with every factual answer.
* Displays **"Last updated from sources: \<date\>"** with every answer.
* Limits answers to a maximum of three sentences.
* Refuses investment-advice, recommendation, and opinion-based queries.
* Does not process or store PII.
* Does not calculate, compare, rank, or predict investment returns.

### 23.2 README Document

A README document shall be provided to explain how the solution is configured, deployed, and used.

The README shall include, at minimum:

#### a. Setup Instructions

* Prerequisites and dependencies.
* Installation/setup steps.
* Configuration requirements.
* Instructions for loading/indexing the approved source content.
* Instructions for running the application.
* Instructions for running the available tests, where applicable.

#### b. Selected AMC and Schemes

* List of the two selected AMCs:
  * ICICI Prudential Mutual Fund.
  * Nippon India Mutual Fund.
* List of the **10 supported schemes**.
* Explicit statement that schemes outside this predefined list are out of scope.

#### c. Architecture Overview

A high-level description of the RAG architecture, including:

* User query.
* Query/intent classification.
* Scheme and scope validation.
* Guardrails.
* Document retrieval.
* Embedding/vector search.
* Relevant context retrieval.
* LLM-based answer generation.
* Response validation.
* Source citation and last-updated information.

The README should also explain how the RAG approach grounds responses in the approved source content and helps minimize unsupported or hallucinated answers.

#### d. Source Policy

The README shall document:

* Approved official public sources.
* Source allowlisting approach.
* Use of official AMC sources and other explicitly approved official sources.
* The fact that the provided third-party Groww URLs are used for **scheme identification/reference purposes only** and are not authoritative answer sources unless explicitly approved.

#### e. Known Limitations

The README shall document known limitations, including:

* Only the 10 predefined schemes are supported.
* The assistant depends on the availability and freshness of approved official sources.
* Information may not reflect a recent change until the source-ingestion/index-refresh process is completed.
* The assistant cannot provide personalized investment advice or recommendations.
* The assistant cannot process account-specific requests or retrieve user-specific statements.
* PII such as PAN, Aadhaar, account/folio numbers, OTPs, email addresses, and phone numbers are not accepted or stored.
* The assistant does not calculate, compare, rank, or predict investment returns.
* Statement-related queries are limited to general procedural guidance.
* If the requested information cannot be verified from an approved official source, the assistant may return a "could not verify" response.

### 23.3 Disclaimer Snippet

The following disclaimer shall be displayed prominently in the FAQ assistant UI:

> **Facts-only. No investment advice.**

The disclaimer shall be visible alongside the welcome message and example questions to clearly communicate the intended scope and limitations of the assistant.
