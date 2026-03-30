# Technical PRD — AI Job Search and Application Management System

## 1. Objective

Build a **production-oriented job search workflow system** that:

- discovers jobs from Swiss job sources,
- normalizes and deduplicates them,
- ranks them against a candidate profile,
- enriches selected jobs with deeper browser extraction,
- generates application assets,
- stores everything in a database and file system,
- supports human review before final actions.

The core runtime should be **LangGraph**, because it is designed for durable execution, persistence, streaming, and human-in-the-loop workflows. LangGraph’s Graph API models workflows as **state + nodes + edges**, while the Functional API can be mixed in for smaller subflows and concurrent tasks. ([LangChain Docs][1])

---

## 2. Starting point

Current state:

- empty folder
- `.env` exists
- contains `GEMINI_API_KEY`

Required additions for the MVP:

- `EXA_API_KEY`
- optional but strongly recommended: `LANGSMITH_API_KEY`

Use the LangChain Google integration via `langchain-google-genai` for Gemini access. LangChain’s current Python packages require **Python 3.10+**, and LangGraph applications should include a `langgraph.json` file plus dependency config and optional `.env`. ([LangChain Docs][2])

---

## 3. Product boundaries

## In scope for MVP

- candidate profile management
- job discovery
- job normalization and deduplication
- job scoring
- company enrichment
- dual browser tool strategy
- document generation
- review queue
- tracker export
- local UI for operator review
- resumable workflow execution

## Out of scope for MVP

- automatic application submission
- Gmail sending
- calendar scheduling
- Gemini Live API
- React frontend
- multi-user RBAC
- cloud deployment automation

---

## 4. Architecture

### Recommended architecture

```plaintext
Streamlit UI
   ↓
FastAPI product/API layer
   ↓
LangGraph workflow runtime
   ├── Exa discovery service
   ├── Browser router
   │     ├── Playwright adapter
   │     └── browser-use adapter
   ├── Scoring service
   ├── Company research service
   ├── Document generation service
   └── Persistence service
   ↓
PostgreSQL + filesystem artifacts + LangGraph checkpoints
```

### Architectural decisions

Use **LangGraph as the core orchestration runtime**, not FastAPI. FastAPI should expose endpoints and UI support, while LangGraph owns the long-running workflow, checkpoints, and resumability. LangGraph persistence saves graph state as checkpoints organized into threads, and interrupts pause execution until resumed. This is the right fit for shortlist approval and document review. ([LangChain Docs][3])

Use **Graph API** for the main workflow and **Functional API** inside specific nodes when parallel work is needed, such as fetching many company pages or enriching multiple shortlisted jobs concurrently. Both APIs share the same runtime and can be used together. ([LangChain Docs][4])

Use **Exa first** for discovery and cleaned content retrieval, because the LangChain Exa integration supports search, summaries, cleaned text, highlights, and similarity search. Only use browser automation when Exa content is incomplete or deeper interaction is needed. ([LangChain Docs][3])

Use **Playwright as the deterministic browser** because its locator/action model includes auto-waiting and actionability checks, reducing flakiness for scripted flows. Keep **browser-use** as the exploratory or fallback browser layer because its current docs position it as an LLM-driven Python browser automation library that can run locally or self-hosted and be customized with tools. ([Playwright][5])

---

## 5. Repository structure

```plaintext
project-root/
├── app/
│   ├── api/
│   │   ├── main.py
│   │   ├── routes/
│   │   └── dependencies.py
│   ├── ui_streamlit/
│   │   ├── Home.py
│   │   └── pages/
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── constants.py
│   │   └── errors.py
│   ├── db/
│   │   ├── session.py
│   │   ├── base.py
│   │   ├── models/
│   │   ├── repositories/
│   │   └── migrations/
│   ├── domain/
│   │   ├── schemas/
│   │   ├── entities/
│   │   └── services/
│   ├── graph/
│   │   ├── state.py
│   │   ├── graph.py
│   │   ├── nodes/
│   │   ├── policies/
│   │   └── interrupts/
│   ├── tools/
│   │   ├── llm/
│   │   ├── exa/
│   │   ├── browser/
│   │   └── documents/
│   ├── storage/
│   └── workers/
├── data/
│   ├── jobs/
│   ├── exports/
│   ├── raw/
│   └── screenshots/
├── tests/
├── scripts/
├── langgraph.json
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
├── .env
├── .env.example
└── README.md
```

A LangGraph application should include `langgraph.json`, dependency declarations, and optional `.env`. For local development, the LangGraph CLI supports local development and production-like testing workflows. ([LangChain Docs][6])

---

## 6. Core subsystems

## 6.1 LLM subsystem

**Provider now:** Gemini through `ChatGoogleGenerativeAI`
**Provider later:** Gemini Live adapter

Responsibilities:

- generate source-aware search queries
- extract structured data from job descriptions
- summarize companies
- explain fit scores
- tailor CV and motivation letter

Rule:

- all extraction and scoring outputs must use typed schemas
- no free-text parsing for critical fields

LangChain structured output is designed to return predictable typed data such as JSON or Pydantic models instead of relying on fragile text parsing. ([LangChain Docs][7])

---

## 6.2 Exa subsystem

Create three services:

1. `ExaDiscoveryService`
2. `ExaCompanyResearchService`
3. `ExaSimilarPagesService`

Use:

- `ExaSearchResults`
- `ExaSearchRetriever`
- `ExaFindSimilarResults`

Default Exa configuration:

- `type="auto"`
- `livecrawl="fallback"` for normal runs
- `livecrawl="always"` for freshness-sensitive sources
- `text_contents_options={"max_characters": ...}`

The current Exa LangChain integration supports advanced options including result limits, search type, live crawl mode, summaries, highlights, and cleaned text retrieval. ([LangChain Docs][8])

---

## 6.3 Browser subsystem

Define one abstraction:

### `BrowserAdapter`

Methods:

- `open(url)`
- `get_text()`
- `get_dom()`
- `extract_links()`
- `click(selector)`
- `fill(selector, value)`
- `wait_for(selector)`
- `screenshot(path)`
- `download(path)`
- `close()`

Implement:

- `PlaywrightAdapter`
- `BrowserUseAdapter`

### Router policy

Default order:

- `PlaywrightAdapter` first
- `BrowserUseAdapter` fallback

Use browser-use first only for:

- exploratory navigation
- unclear page structures
- highly dynamic interaction-heavy pages

Playwright should be locator-first and selector-stable because locators are the central abstraction for retryability and auto-waiting. browser-use should remain the more agentic layer. ([Playwright][9])

---

## 6.4 Persistence subsystem

Use **three separate storage layers**:

### Business database

PostgreSQL tables for:

- candidate profiles
- search preferences
- job sources
- job postings
- company records
- applications
- document metadata
- decisions
- run records
- browser attempts

### Workflow persistence

LangGraph checkpoints and threads for:

- resumable runs
- paused interrupts
- debug state
- time-travel/fault recovery

### File storage

Filesystem for:

- generated `.docx`
- raw job text
- screenshots
- HTML snapshots
- tracker `.xlsx`

LangGraph persistence stores checkpoints at each step and organizes them into threads; this is meant for workflow state, not for replacing domain/business tables. ([LangChain Docs][3])

---

## 7. Data model

Minimum tables:

### `candidate_profiles`

- id
- full_name
- base_cv_path
- languages
- locations
- visa_status
- preferred_roles
- years_experience
- skills_json
- constraints_json

### `search_profiles`

- id
- candidate_id
- title_patterns
- location_filters
- source_filters
- language_filters
- seniority_filters
- exclusion_rules

### `job_sources`

- id
- name
- source_type
- base_url
- enabled
- crawl_policy_json

### `job_postings`

- id
- source_id
- external_id
- canonical_url
- title
- company_name
- location
- language
- raw_text
- normalized_text
- summary
- discovered_at
- posted_at
- dedupe_hash
- status

### `job_versions`

- id
- job_posting_id
- captured_at
- snapshot_hash
- raw_html_path
- raw_text_path

### `companies`

- id
- name
- website
- summary
- careers_url
- metadata_json

### `applications`

- id
- job_posting_id
- candidate_id
- fit_score
- score_reasons_json
- status
- notes
- reviewer_decision

### `application_documents`

- id
- application_id
- type
- file_path
- version
- generated_at

### `workflow_runs`

- id
- candidate_id
- langgraph_thread_id
- current_state
- started_at
- finished_at
- status

### `browser_attempts`

- id
- job_posting_id
- adapter
- started_at
- success
- error_type
- screenshot_path
- html_path

---

## 8. Workflow spec

## Main graph: `job_search_pipeline`

### State

- candidate profile
- search request
- built queries
- discovered items
- normalized jobs
- shortlisted jobs
- browser tasks
- enriched jobs
- generated documents
- pending reviews
- failures
- metrics

### Nodes

1. `load_candidate_profile`
2. `load_search_profile`
3. `build_queries`
4. `discover_jobs_exa`
5. `normalize_jobs`
6. `dedupe_jobs`
7. `initial_score_jobs`
8. `select_for_browser_enrichment`
9. `route_browser_adapter`
10. `extract_job_details`
11. `research_company`
12. `rescore_jobs`
13. `interrupt_shortlist_review`
14. `generate_documents`
15. `interrupt_document_review`
16. `persist_outputs`
17. `export_tracker`

LangGraph recommends designing workflows as discrete nodes with decisions and transitions through shared state, which matches this pipeline directly. ([LangChain Docs][10])

---

## 9. Human review design

Use LangGraph interrupts at two mandatory gates:

### Gate 1 — shortlist review

Pause after rescoring.
Reviewer chooses:

- reject
- keep for later
- approve for documents

### Gate 2 — document review

Pause after document generation.
Reviewer chooses:

- regenerate
- edit manually
- mark ready to apply

Interrupts save graph state using persistence and wait until resumed, which makes them the correct technical mechanism for these approvals. ([LangChain Docs][11])

---

## 10. API spec

FastAPI should expose product endpoints only.

### Required endpoints

- `GET /health`
- `POST /profiles`
- `GET /profiles/{id}`
- `POST /search-profiles`
- `POST /runs/discovery`
- `POST /runs/full`
- `GET /runs/{id}`
- `POST /runs/{id}/resume`
- `GET /jobs`
- `GET /jobs/{id}`
- `POST /jobs/{id}/approve-shortlist`
- `POST /jobs/{id}/generate-docs`
- `POST /jobs/{id}/approve-docs`
- `GET /applications`
- `GET /documents/{id}/download`
- `GET /exports/tracker`

Rule:

- UI never talks directly to DB
- UI never invokes tools directly
- all graph execution goes through service layer

---

## 11. UI spec for now

Use Streamlit as an internal operator console.

### Pages

- Home / system status
- Candidate profile
- Search preferences
- Sources
- Run control
- Jobs inbox
- Shortlist review
- Job detail
- Documents
- Tracker export

This is temporary.
The backend contracts should already be ready for a future React frontend.

---

# Step-by-step milestones

## Milestone 0 — Bootstrap

### Goal

Create the runnable foundation from the empty folder.

### Tasks

- initialize Python project
- add `pyproject.toml`
- add `.env.example`
- add config loader
- add structured logging
- add `langgraph.json`
- add FastAPI app
- add Streamlit app
- add Dockerfile
- add docker-compose with PostgreSQL
- add test/lint setup

### Deliverables

- `uvicorn app.api.main:app --reload` works
- `streamlit run app/ui_streamlit/Home.py` works
- `langgraph dev` works
- README includes setup steps

### Definition of done

- `/health` returns OK
- project starts without DB errors
- environment loading works

---

## Milestone 1 — Database and repositories

### Goal

Create the domain storage layer.

### Tasks

- add SQLAlchemy models
- add Alembic
- add repository pattern
- add file path manager
- add artifact metadata storage

### Deliverables

- initial migration
- repository classes
- seedable dev database

### Definition of done

- can create candidate profile
- can create job posting
- can create application record
- migrations run cleanly

---

## Milestone 2 — LangGraph core

### Goal

Build the first real workflow shell.

### Tasks

- define graph state
- create graph skeleton
- add placeholder nodes
- add thread-aware run invocation
- add checkpointing
- connect tracing

### Deliverables

- `job_search_pipeline` graph
- run creation service
- run inspection service

### Definition of done

- graph executes start to finish with mock data
- state is persisted
- thread can be resumed later

---

## Milestone 3 — Exa discovery layer

### Goal

Make job discovery work without browser automation.

### Tasks

- implement `ExaDiscoveryService`
- implement query builder
- normalize results into internal schema
- store cleaned text and metadata
- dedupe by canonical URL + hash

### Deliverables

- one callable discovery pipeline
- source-aware query templates
- stored normalized jobs

### Definition of done

- a manual run finds jobs and stores them
- no browser required for baseline discovery

---

## Milestone 4 — Scoring and structured extraction

### Goal

Rank jobs reliably.

### Tasks

- define Pydantic schemas for extracted job data
- add structured extraction prompts
- add hybrid scoring engine
- deterministic features:
  - location fit
  - language fit
  - seniority fit
  - skill overlap
  - source trust

- LLM features:
  - fit explanation
  - risk flags
  - likely relevance

### Deliverables

- `JobExtraction`
- `JobFitScore`
- `JobRedFlags`

### Definition of done

- each job receives a structured extraction and fit score
- scores are reproducible enough for review

---

## Milestone 5 — Browser layer

### Goal

Support deep extraction when Exa is insufficient.

### Tasks

- implement `BrowserAdapter`
- implement Playwright adapter
- implement browser-use adapter
- implement router
- save screenshots and HTML on failures
- add retry/fallback policy

### Deliverables

- working browser router
- browser attempt logs

### Definition of done

- can deep-extract at least one complex job page
- fallback from one adapter to the other works

---

## Milestone 6 — Company research

### Goal

Enrich shortlisted jobs with company context.

### Tasks

- use Exa to find:
  - official company site
  - careers page
  - about page
  - relevant public pages

- use `ExaFindSimilarResults` where useful
- create company summary service

### Deliverables

- company summary object
- company metadata persistence

### Definition of done

- shortlisted jobs have company context attached

---

## Milestone 7 — Interrupt-based review flow

### Goal

Put the human in the loop.

### Tasks

- add shortlist review interrupt
- add document review interrupt
- add resume endpoints
- add Streamlit controls for resume actions

### Deliverables

- review queue
- persisted pause/resume behavior

### Definition of done

- run pauses for approval
- reviewer action resumes same thread

---

## Milestone 8 — Document generation

### Goal

Generate application artifacts.

### Tasks

- implement tailored CV generator
- implement motivation letter generator
- implement company summary document
- implement job folder organizer
- implement tracker Excel export

### Deliverables

Per job folder:

- raw description
- normalized JSON
- company summary
- tailored CV
- motivation letter
- metadata

### Definition of done

- approved job creates a full artifact bundle
- file paths are saved in DB

---

## Milestone 9 — Streamlit operator UI

### Goal

Create a usable internal product.

### Tasks

- build candidate profile page
- build search preferences page
- build run trigger page
- build jobs inbox
- build shortlist review page
- build document review page
- build export page

### Deliverables

- operator can trigger, inspect, approve, export

### Definition of done

- one full run can be managed from UI

---

## Milestone 10 — Reliability and observability

### Goal

Make the system debuggable.

### Tasks

- enable LangSmith tracing
- add run metadata
- add per-node timing
- add browser diagnostics
- add error taxonomy
- add retry strategy

LangSmith observability is intended for visualizing execution steps, debugging locally, evaluating performance, and monitoring applications. ([LangChain Docs][12])

### Definition of done

- failures are diagnosable by node, tool, and source
- traces show the workflow clearly

---

## Milestone 11 — Testing and evaluation

### Goal

Prevent regressions.

### Tasks

- add unit tests for repositories
- add unit tests for scoring
- add integration tests for Exa service
- add integration tests for graph
- add browser adapter contract tests
- add evaluation dataset for ranking quality

### Definition of done

- CI can catch breaking changes before merge

---

# Immediate execution plan for coding agents

Tell them to do this first, in order:

1. create the repo skeleton
2. set up Python 3.10+
3. add FastAPI, Streamlit, SQLAlchemy, Alembic
4. add LangGraph and `langgraph.json`
5. add Gemini integration via `langchain-google-genai`
6. add Exa integration via `langchain-exa`
7. add PostgreSQL docker setup
8. add base graph with mock nodes
9. add domain models and migrations
10. add Exa discovery service
11. wire discovery into graph
12. add LangSmith tracing
13. only then start browser adapters

---

# Non-negotiable engineering rules

- LangGraph is the orchestration runtime.
- FastAPI is the product/API layer, not the agent brain.
- Exa is the default discovery engine.
- Playwright is the deterministic browser.
- browser-use is the exploratory/fallback browser.
- Every important extraction returns typed structured output.
- Every pause point uses LangGraph interrupts.
- Business DB and workflow checkpoints stay separate.
- No direct UI-to-tool access.
- Every tool wrapper must be mockable.
- Every external call must be logged with enough metadata to debug.

---

# First ticket for your coding agents

**Ticket 1 — Foundation**

Build the initial repository from the empty folder with:

- Python project setup
- `pyproject.toml`
- `.env.example`
- config loader
- FastAPI app with `/health`
- Streamlit app with one page
- PostgreSQL via Docker Compose
- SQLAlchemy base + Alembic
- `langgraph.json`
- minimal LangGraph graph with mock state and mock nodes
- LangSmith tracing hooks
- README with exact commands

Acceptance criteria:

- app runs locally
- graph runs locally
- database migrations apply
- UI opens
- `/health` works
- a mock graph run can be started and inspected

If you want, I’ll turn this into a **developer task board** next, with one ticket per milestone and exact file-level instructions.

[1]: https://docs.langchain.com/oss/python/langgraph/overview?utm_source=chatgpt.com "LangGraph overview - Docs by LangChain"
[2]: https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai?utm_source=chatgpt.com "ChatGoogleGenerativeAI integration - Docs by LangChain"
[3]: https://docs.langchain.com/oss/python/langgraph/persistence?utm_source=chatgpt.com "Persistence - Docs by LangChain"
[4]: https://docs.langchain.com/oss/python/langgraph/choosing-apis?utm_source=chatgpt.com "Choosing between Graph and Functional APIs"
[5]: https://playwright.dev/python/docs/actionability?utm_source=chatgpt.com "Auto-waiting | Playwright Python"
[6]: https://docs.langchain.com/oss/python/langgraph/application-structure?utm_source=chatgpt.com "Application structure - Docs by LangChain"
[7]: https://docs.langchain.com/oss/python/langchain/structured-output?utm_source=chatgpt.com "Structured output - Docs by LangChain"
[8]: https://docs.langchain.com/oss/python/langgraph/quickstart?utm_source=chatgpt.com "Quickstart - Docs by LangChain"
[9]: https://playwright.dev/python/docs/api/class-locator?utm_source=chatgpt.com "Locator | Playwright Python"
[10]: https://docs.langchain.com/oss/python/langgraph/thinking-in-langgraph?utm_source=chatgpt.com "Thinking in LangGraph - Docs by LangChain"
[11]: https://docs.langchain.com/oss/python/langgraph/interrupts?utm_source=chatgpt.com "Interrupts - Docs by LangChain"
[12]: https://docs.langchain.com/oss/python/langgraph/observability?utm_source=chatgpt.com "LangSmith Observability - Docs by LangChain"
