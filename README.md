# BriefReady

### Turning Unclear Client Requests into Structured, Evidence-Backed Project Briefs

BriefReady is an AI-powered requirement clarification platform that transforms informal client messages into structured, editable project briefs. It helps freelancers, developers, and small teams understand what a client has actually requested, identify ambiguities, and determine which decisions need clarification before development begins.

Unlike conventional AI tools that may fill missing information with assumptions, BriefReady follows an evidence-based approach. Every confirmed requirement is grounded in the original client message and validated through deterministic verification.

---

## The Problem

Client requests often arrive through informal messages such as:

> "Build a modern website quickly with all the necessary features."

Although the request communicates a general intention, several important details remain unanswered:

- How many pages are required?
- Which features should be implemented?
- Who will provide the content and images?
- What does "modern" actually mean?
- What is the expected delivery date?
- What defines successful project completion?

Unverified assumptions can lead to scope creep, unnecessary rework, missed deadlines, and disagreements between clients and developers.

**BriefReady addresses this problem by making missing and ambiguous requirements visible before development starts.**

---

## Key Features

### 1. Structured Requirement Extraction

Transforms unstructured client messages into organized project requirements, including:

- Deliverables
- Features and functionalities
- Project constraints
- Deadlines and timelines
- Responsibilities
- Acceptance criteria

### 2. Three-Level Requirement Classification

Every extracted requirement is categorized into three statuses:

| Status | Description |
|---|---|
| Confirmed | Explicitly mentioned and supported by a verified source quote. |
| Unclear | Mentioned but insufficiently specific to become a precise requirement. |
| Missing | Not provided and requires a decision from the client. |

### 3. Evidence-Based Verification

Every confirmed or unclear point is linked to the exact words in the original client request.

A Python-based verification engine checks character offsets and ensures that the extracted quotation matches the original text at the specified character span.

### 4. Vague Language Detection

Identifies subjective and ambiguous expressions such as:

- Modern
- Simple
- Quickly
- ASAP
- User-friendly

These expressions are flagged for clarification rather than interpreted as precise specifications.

### 5. Intelligent Gap Analysis

Identifies unanswered project decisions, including:

- Missing deadlines
- Page counts
- Content ownership
- Required features
- Acceptance criteria

### 6. Prioritized Client Questions

Generates concise follow-up questions and ranks them according to their potential impact on project scope and schedule.

### 7. Editable Brief Workspace

- View the original request alongside the generated analysis.
- Highlight source quotations.
- Edit generated requirements and questions.
- Save drafts locally using browser `localStorage`.
- Copy the finalized brief and clarification questions.

### 8. Offline Demo Support

Pre-built sample fixtures provide predictable demonstration results when the model API or network is unavailable.

Fallback results are clearly identified to distinguish demo output from live AI-generated analysis.

---

## How It Works

BriefReady follows a structured processing pipeline:

```text
       Client Request
             |
             v
    Vague Language Detection
             |
             v
      AI Requirement
         Extraction
             |
             v
     Evidence Verification
       (Python Engine)
             |
             v
        Gap Analysis
             |
             v
     Question Prioritization
             |
             v
       Structured Brief
             |
             v
      Editable Workspace
```

### Processing Pipeline

1. **Input:** The user pastes an informal project request.
2. **Vagueness Detection:** A Python preprocessing module scans the message for ambiguous terms and records their character positions.
3. **AI Extraction:** A structured LLM call extracts candidate requirements and classifies them.
4. **Evidence Verification:** A deterministic Python verifier checks whether the supplied quotation exactly matches the original text at the specified character span.
5. **Gap Analysis:** Missing project decisions are identified using predefined rules.
6. **Question Ranking:** Follow-up questions are prioritized according to scope and schedule impact.
7. **Output:** An editable project brief, evidence references, unresolved decisions, and client clarification questions are presented.

---

## Core Design Principles

- **Evidence over assumptions:** Requirements must be supported by the original client message.
- **Deterministic verification:** Python validates evidence independently of the LLM.
- **Transparency:** Missing and unclear information is explicitly identified.
- **Human control:** Users can edit the generated brief before finalizing it.
- **Reliability:** Offline fixtures support predictable demonstrations when live AI services are unavailable.

---

## Expected Output

Given an informal request, BriefReady produces:

1. Structured project requirements.
2. Confirmed, unclear, and missing classifications.
3. Source quotations and evidence references.
4. Detected vague expressions.
5. Unresolved project decisions.
6. Prioritized clarification questions.
7. An editable project brief.

---

## Project Goals

BriefReady aims to reduce communication gaps between clients and developers, improve requirement clarity, and minimize avoidable development rework.

By combining AI-powered extraction with deterministic evidence verification, the platform makes requirement clarification more transparent, reliable, and actionable.

---

**BriefReady — Clarify Before You Build.**

---

## Run BriefReady

Requirements: Python 3.10 or newer.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 4173
```

Open **http://127.0.0.1:4173**.

## API

`POST /api/analyze` accepts:

```json
{"text":"Build a modern website quickly. We need all the necessary features. Please include a contact page."}
```

It returns the original request as `source`, verified `confirmed`, `unclear`, `missing`, `vague_terms`, prioritized `questions`, an editable `brief`, and provider status. The previous `source` request key remains accepted for compatibility; new clients should send `text`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `BRIEFREADY_PROVIDER` | auto | `openai` when `OPENAI_API_KEY` is set; otherwise deterministic offline extraction. Set `fixture` to force offline mode. |
| `OPENAI_API_KEY` | unset | Server-side API key for OpenAI. Never expose it in browser code. |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible API base |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model name |
| `BRIEFREADY_VAGUE_TERMS` | `modern,quickly,simple,user-friendly,asap,all the necessary features` | Comma-separated vague terms |

When `OPENAI_API_KEY` is configured, BriefReady uses OpenAI structured JSON extraction at low temperature and reports `live` only after a valid provider response. Every candidate still passes deterministic exact-quote and Unicode character-offset verification before it can be confirmed. If the key is absent or the provider response/request fails, the UI explicitly labels its result as offline rule-based extraction; it never claims that fallback output came from live AI. For HTTP error responses, the fallback message includes only the HTTP status code and generic API-configuration/account-access guidance; it does not expose upstream response details or establish the specific cause.

## Tests

```powershell
python -m pytest -q
```
