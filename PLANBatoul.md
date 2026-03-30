Here’s the plan I’d hand to coding agents.

Given your stack, I would build this as a **deterministic product with an agentic research layer**, not as “one giant autonomous agent.” Deep Agents is a good fit for multi-step planning, subagents, filesystem-backed context, and persistent memory; LangSmith Agent Server gives you assistants, threads, runs, and scheduled cron execution; OpenAI’s current API direction is the Responses API with function calling; Exa supports recurring deduplicated searches via Monitors + webhooks; and authenticated browser workflows should run through `browser-use` against your remote browser session when needed. ([LangChain Docs][1])

One important design choice: **do not make async Deep Agents part of v1’s critical path**. The async subagents feature is still documented as a preview and requires deployment on LangSmith Deployments, so for production v1 I would use normal backend jobs for scheduled scans and use synchronous Deep Agents only where agentic reasoning is actually valuable. That is an inference from the docs, but it is the safer engineering path. ([LangChain Docs][2])

For LinkedIn, do **not** build around a local personal Chrome profile or the `agent-browser` skill. Use supervised browser automation through your **remote browser session** instead, and treat LinkedIn access as an explicitly authenticated operator workflow rather than a generic background crawler.

## 1) Product definition

### Product goal

Build a web app that helps one candidate discover and track **new médecin assistant openings in Swiss Romande** with:

- on-demand scans
- scheduled daily scans
- deduplicated alerts
- scoring against her profile
- a review dashboard
- later, supervised browser assistance for application preparation

### v1 scope

- Single-user app
- Job discovery from web pages, hospital career pages, and search-driven discovery
- Daily recurring scans
- Deduplication
- LLM-assisted extraction + scoring
- Alert feed in UI
- Manual “Scan now”
- Job tracker with statuses
- Saved search profiles

### v1 non-goals

- Fully autonomous one-click application submission
- Full CRM for multiple candidates
- CV/motivation-letter generation engine
- Fully unsupervised LinkedIn/browser automation

## 2) Recommended architecture

### Monorepo

Use a pnpm workspace with four packages:

- `apps/web` → React + Vite + TanStack Query + tRPC client
- `apps/api` → Fastify + tRPC server + scheduler/webhooks
- `packages/db` → schema, migrations, repositories
- `packages/agents` → Deep Agents, prompts, tools, extractors, scoring logic

Optional later:

- `packages/browser-worker` → isolated browser automation runner
- `packages/shared` → Zod schemas, DTOs, constants

### Core technical principle

Use **deterministic code for orchestration and storage**, and use LLMs only for:

- search query expansion
- messy page extraction
- normalization from unstructured pages
- ranking explanation
- alert summarization

That keeps the system debuggable.

### Documentation lookup rule

Use **Context7 first** when you need current framework or library docs during implementation. Prefer official and primary-source documentation over ad hoc search results.

### Infra

- DB: PostgreSQL
- Cache/queue: Redis
- Scheduler: app scheduler or LangSmith cron for agent runs
- Object store later for attachments/screenshots
- Observability: LangSmith tracing for agent calls, normal app logs for everything else

Deep Agents is strongest when you need planning, context isolation, subagents, and persistent context; LangSmith can trace these requests and provide persistence around assistants/threads/runs. ([LangChain Docs][1])

## 3) High-level system flow

1. User creates a **Candidate Profile** and one or more **Saved Searches**
2. User clicks **Scan now** or a daily schedule triggers automatically
3. Discovery layer runs:
   - Exa search / Exa monitor results
   - source-specific fetchers
   - browser fallback only when needed

4. Raw pages are normalized into a `JobPosting`
5. Deduper checks whether job is new/updated/already known
6. Matcher scores job against profile and saved-search filters
7. New or updated relevant jobs create alerts
8. Frontend shows:
   - new alerts
   - all tracked jobs
   - status per source/run
   - why a job matched

## 4) Data model

Define these entities first.

### `candidate_profile`

- `id`
- `full_name`
- `languages` (EN native, FR B2, AR native)
- `mebeko_status`
- `target_regions` (Vaud, Valais, Genève, Neuchâtel, Fribourg, Jura, etc.)
- `target_titles`
- `specialty_preferences`
- `hospital_categories` (A/B/C/unknown)
- `notes`
- `created_at`, `updated_at`

### `saved_search`

- `id`
- `candidate_profile_id`
- `name`
- `enabled`
- `schedule_type` (`manual`, `daily`)
- `timezone`
- `query_policy_json`
- `hard_filters_json`
- `soft_preferences_json`
- `last_run_at`

### `source`

- `id`
- `name`
- `type` (`exa`, `career_page`, `linkedin`, `manual`)
- `base_url`
- `auth_mode`
- `fetch_strategy`
- `enabled`

### `scan_run`

- `id`
- `saved_search_id`
- `trigger_type` (`manual`, `scheduled`, `webhook`)
- `status`
- `started_at`, `ended_at`
- `stats_json`
- `error_json`

### `raw_document`

- `id`
- `scan_run_id`
- `source_id`
- `url`
- `canonical_url`
- `title`
- `fetched_at`
- `content_hash`
- `raw_html`
- `raw_text`
- `metadata_json`

### `job_posting`

- `id`
- `source_id`
- `source_job_key`
- `canonical_url`
- `title`
- `employer`
- `location`
- `region`
- `hospital_category`
- `specialty`
- `employment_type`
- `language_requirements`
- `posted_at`
- `deadline_at`
- `description_text`
- `normalized_json`
- `extraction_confidence`
- `status` (`new`, `seen`, `archived`, `closed`)

### `job_match`

- `id`
- `job_posting_id`
- `candidate_profile_id`
- `score`
- `hard_filter_pass`
- `reasons_json`
- `summary`

### `job_alert`

- `id`
- `job_match_id`
- `kind` (`new`, `updated`, `closing_soon`)
- `seen_at`
- `notified_at`

### `application_tracker`

- `id`
- `job_posting_id`
- `status` (`not_started`, `reviewing`, `ready`, `applied`, `interview`, `rejected`)
- `folder_path`
- `notes`
- `updated_at`

## 5) Agent design

## Main supervisor

One Deep Agent supervisor inside `packages/agents`, but keep it behind typed service functions.

### Subagents

1. `query-planner`
   - expands the saved search into concrete search queries
   - produces Exa queries + source-specific query variants

2. `job-researcher`
   - inspects search results/pages
   - decides whether a page is likely a real posting, listing page, or irrelevant

3. `extractor`
   - extracts structured fields from messy pages into strict JSON

4. `matcher`
   - scores job vs candidate profile
   - returns machine-readable score + human-readable explanation

5. `browser-fallback`
   - only used when normal fetching fails or page is JS-heavy/login-gated

Use synchronous subagents in v1, and stream progress to the UI if you want operator visibility. Deep Agents supports subagent streaming and subgraph events for exactly this kind of UX. ([LangChain Docs][4])

### Human approval gates

Put approval around:

- browser login/auth import
- any future application submission step
- destructive updates to source configs

Deep Agents supports interrupt-based human approval for sensitive tools. ([LangChain Docs][5])

## 6) Search/discovery strategy

### Primary discovery

Use Exa first for:

- web discovery
- fresh search
- recurring monitoring
- deduplicated new-result detection via webhook

Exa Monitors already supports recurring searches with webhook delivery and automatic deduplication against previous runs, so it is a strong fit for daily alerting. ([Exa][6])

### Secondary discovery

Use source adapters for known sites:

- hospital career pages
- clinic career pages
- LinkedIn only as supervised/authenticated source where appropriate

### Fallback

Use browser automation only when:

- content is JS-rendered
- page requires login/session
- source markup is unstable
- you need repeat inspection through the user's remote browser session
- LinkedIn access is required

## 7) API spec

### Candidate/search management

- `GET /trpc/candidate.get`
- `POST /trpc/candidate.upsert`
- `GET /trpc/search.list`
- `POST /trpc/search.create`
- `POST /trpc/search.update`
- `POST /trpc/search.enable`
- `POST /trpc/search.disable`

### Scanning

- `POST /trpc/scan.runNow`
- `GET /trpc/scan.listRuns`
- `GET /trpc/scan.getRun`
- `POST /webhooks/exa/monitor`

### Jobs

- `GET /trpc/jobs.list`
- `GET /trpc/jobs.get`
- `POST /trpc/jobs.markSeen`
- `POST /trpc/jobs.archive`
- `POST /trpc/jobs.updateTrackerStatus`

### Alerts

- `GET /trpc/alerts.list`
- `POST /trpc/alerts.markSeen`

### Admin/source config

- `GET /trpc/sources.list`
- `POST /trpc/sources.upsert`
- `POST /trpc/sources.testFetch`

## 8) Milestones for coding agents

## Milestone 0 — bootstrap from empty folder

Create:

- pnpm workspace
- Biome config
- TypeScript base config
- packages/apps layout
- `.env.example`
- basic README
- Docker Compose for Postgres + Redis

Done when:

- `pnpm install`
- `pnpm lint`
- `pnpm typecheck`
- `pnpm dev` starts web + api

## Milestone 1 — schema + repositories

Implement:

- DB schema for all entities above
- migrations
- repository layer
- seed with one candidate profile and one saved search

Done when:

- app can create/read saved searches
- sample rows exist
- all DTOs validated with Zod

## Milestone 2 — Fastify + tRPC base

Implement:

- Fastify server
- tRPC router
- health endpoint
- structured error model
- logger
- job queue abstraction

Done when:

- frontend can query candidate + saved searches
- backend returns typed data end-to-end

## Milestone 3 — Exa ingestion pipeline

Implement:

- Exa client wrapper
- “manual scan now”
- saved search → query planner → Exa search
- raw result persistence
- canonicalization + deduplication

Done when:

- one button triggers a scan
- jobs appear in DB
- repeat scans do not create duplicates

## Milestone 4 — extraction + normalization agent

Implement:

- extraction prompt
- strict JSON output schema
- OpenAI Responses wrapper
- fallback retry strategy
- confidence scoring

OpenAI’s Responses API supports stateful interaction and function calling, which fits this extraction pipeline well. ([OpenAI Platform][7])

Done when:

- raw pages become normalized `job_posting` rows
- invalid outputs are rejected/retried
- extraction confidence is stored

## Milestone 5 — matching + alerts

Implement:

- hard filters
- soft score
- reasons JSON
- alert generation
- unseen alert counter

Done when:

- new relevant jobs create alerts
- job cards show “why matched”

## Milestone 6 — frontend dashboard

Implement pages:

- Overview
- Saved Searches
- Alerts
- Jobs
- Job Detail
- Scan Runs

Done when:

- user can create a search
- click scan now
- inspect results
- update tracker status

## Milestone 7 — scheduling

Pick one:

- Exa Monitor webhook as primary recurring engine
- or app cron / LangSmith cron for recurring scans

LangSmith supports assistants, threads, runs, and cron jobs, and thread cron creation supports a timezone field; if you use it, explicitly set `Europe/Zurich`. ([LangChain Docs][8])

Done when:

- one saved search runs daily automatically
- new jobs land as alerts without manual action

## Milestone 8 — browser fallback

Implement:

- browser-use wrapper
- remote browser session strategy
- auth import flow
- page capture → text extraction → persistence

Done when:

- a JS-heavy or authenticated page can still be ingested
- LinkedIn inspection runs through the remote browser session

## Milestone 9 — observability + hardening

Implement:

- LangSmith tracing
- run correlation IDs
- prompt/version registry
- retry/backoff
- timeout policy
- rate limits
- source health view

Done when:

- every scan run is traceable
- failed sources are visible
- prompts are versioned

## 9) Rules for coding agents

Use these as implementation constraints:

- Keep business rules in typed services, not buried in prompts.
- Use Context7 first for library/framework documentation lookup.
- All LLM outputs must validate against Zod schemas.
- Persist raw source data before normalization.
- Never couple UI components directly to DB models.
- Every scan step must be idempotent.
- Every job must have a canonical URL + dedupe key.
- Browser automation must run behind an explicit adapter interface.
- Treat LinkedIn/browser auth as supervised infrastructure through the remote browser session, not magic.
- Keep v1 single-user and simple.
- Build for traceability over cleverness.

## 10) First execution order for your agents

Tell your coding agents to do this in order:

1. bootstrap monorepo
2. add Postgres/Redis and schema
3. stand up Fastify + tRPC
4. build saved-search CRUD
5. build scan-run pipeline with Exa
6. persist raw results
7. add extraction/normalization agent
8. add dedupe + matching
9. ship dashboard
10. add daily scheduling
11. add browser fallback
12. add tracing + hardening

## 11) Best v1 architecture choice

If I were setting direction today, I would choose:

- **Fastify + tRPC + Postgres + Redis**
- **React + Vite + TanStack Query**
- **OpenAI Responses API** for extraction/scoring tools
- **Deep Agents** for the research/extraction orchestration layer only
- **Exa** for discovery + recurring monitoring
- **browser-use** only for fallback/authenticated inspection, including LinkedIn through the remote browser session
- **LangSmith tracing**, but **not async Deep Agents in v1**

That gives you a stable product core and still leaves room for a more autonomous agentic v2. ([LangChain Docs][1])

I can turn this into a tighter **engineering PRD template** next, with user stories, acceptance criteria, endpoints, and package-by-package task tickets.

[1]: https://docs.langchain.com/oss/javascript/deepagents/overview "Deep Agents overview - Docs by LangChain"
[2]: https://docs.langchain.com/oss/javascript/deepagents/async-subagents "Async subagents - Docs by LangChain"
[4]: https://docs.langchain.com/oss/javascript/deepagents/streaming "Streaming - Docs by LangChain"
[5]: https://docs.langchain.com/oss/javascript/deepagents/human-in-the-loop?utm_source=chatgpt.com "Human-in-the-loop - Docs by LangChain"
[6]: https://exa.ai/docs/reference/monitors-api-guide-for-coding-agents "Monitors API Reference - Exa"
[7]: https://platform.openai.com/docs/api-reference/responses/list?ref=test-ippon.ghost.io "Responses | OpenAI API Reference"
[8]: https://docs.langchain.com/langsmith/cron-jobs "Use cron jobs - Docs by LangChain"
