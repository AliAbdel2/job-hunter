# Current Implementation Plan

## Summary

This file captures the plan the codebase is currently following.

The active implementation direction is:

- Python-first
- `FastAPI` as the API layer
- `LangGraph` as the workflow and agent orchestration layer
- `LangChain` as the model-facing tool-calling and retrieval layer
- `PostgreSQL` later, `SQLite` for local bootstrap
- `Chroma` for local user-profile retrieval
- `Exa`, `Playwright`, and `browser-use` as agent-callable tools
- `uv` for dependency management and execution
- `ruff` for static checks

The main product direction is:

- analyze the user's CV and profile before search
- build a retrieval-ready knowledge base for the user
- discover jobs from search and browser flows
- normalize them into a shared candidate schema
- verify and enrich selected jobs with browser automation
- support supervised application-flow inspection without real submission
- persist search results, company artifacts, and drafts to the filesystem
- let the agent draft documents and emails without sending them
- keep browser work visible to the operator

## Current Decisions

- Use **Context7 first** for library and framework docs during implementation.
- Keep `LangGraph` as the orchestration runtime.
- Make tool choice agentic: the LLM decides which tool to call next.
- Use `LangChain` for chat model binding, tool definitions, tool-call execution, and retrieval integration.
- Expose `Exa`, `Playwright`, and `browser-use` as first-class tools used by the LangGraph agent.
- Run a required user-profiling and retrieval setup phase before search begins.
- Treat `browser-use` as a browser tool backend, not as the main top-level agent framework.
- Use manual authentication for LinkedIn; the system reuses an existing logged-in browser, profile, or CDP session.
- Never submit an application automatically.
- Application probing may click `Apply` and intermediate steps, and may fill safe dummy text, but must stop before final submission.
- Keep both API styles:
  - `/jobs/discover` remains deterministic.
  - `/agent/run` is the agentic LangGraph entrypoint.

## Implemented Foundation

Already implemented:

- FastAPI app with `/health`, `/jobs/discover`, and `/agent/run`
- LangGraph discovery graph
- basic agent graph entrypoint
- Pydantic schemas for discovery and agent requests/responses
- SQLAlchemy models and session bootstrap
- Exa-backed live discovery service
- browser adapter contract
- Playwright adapter with:
  - visible Chrome launch
  - persistent-profile support
  - CDP attach support
  - discovery
  - verification
  - application-flow probing
- browser-use adapter with:
  - real `BrowserSession` integration
  - async session handling
  - discovery
  - verification
  - application-flow probing
  - Playwright fallback for discovery when browser-use search-page extraction is weak

Planned next implementation:

- replace the current `agent_graph` single-node wrapper with a real LangGraph agent and tool loop
- add `LangChain` model integration for chat, tools, and retrieval
- add user-profile ingestion and Chroma-backed retrieval
- add explicit tool wrappers for `Exa`, `Playwright`, and `browser-use`
- add persistence tools for search, company, and job artifacts
- add drafting tools for documents and emails

## User Profiling and RAG

Before search starts, the agent must analyze the user's CV and any structured user profile data.

The user knowledge pipeline will:

- ingest CV text and user profile fields
- chunk and tokenize the content deterministically for retrieval
- create retrieval-ready documents with metadata
- store those documents in a local `Chroma` collection
- support refresh and re-index when the CV or user profile changes

The agent will retrieve grounded user context before or during search and later drafting to inform:

- preferred roles
- skills
- experience
- location and language constraints
- notable strengths
- exclusions or constraints

Retrieved user context becomes part of agent state and is available to search, filtering, verification, and drafting steps.

## Tooling Surface

The LangGraph agent should have access to these tool families.

User-profile and retrieval tools:

- `index_user_profile(cv_text, user_metadata)`
- `retrieve_user_context(query, limit)`

Search and browser tools:

- `exa_search_jobs(query, limit)`
- `playwright_discover_jobs(query, limit)`
- `playwright_verify_job(url)`
- `browser_use_discover_jobs(query, limit)`
- `browser_use_verify_job(url)`
- `browser_use_probe_application(url)`

Persistence tools:

- `save_search_results(run_id, jobs)`
- `save_company_folder(company_name, company_payload, jobs)`
- `save_job_artifact(job_payload, folder_path)`

Drafting tools:

- `update_document(content)`
- `save_document(filename)`
- `update_email_draft(content, subject=None, recipients=None)`
- `save_email_draft(filename)`

Tool behavior:

- tools return structured JSON-serializable payloads, except where draft body content is itself the artifact
- discovery tools return normalized job candidates
- retrieval tools return compact grounded context snippets plus metadata
- drafting tools let the agent iteratively build content in memory and persist it when complete
- browser tools may navigate and click internally during discovery and supervised inspection, but must preserve the no-upload, no-legal-attestation, and no-final-submit restrictions

## Discovery Strategy

### Exa

Use Exa as the broad-search discovery tool.

Current behavior:

- live Exa API requests
- query shaping toward openings, jobs, and careers
- domain exclusions for noisy profile-heavy sources
- post-filtering to reject profile-like or generic irrelevant pages

Known limitation:

- Exa can still return listing pages, not only single-job pages

Role in the new architecture:

- `Exa` is a first-class tool the LangGraph agent may choose during discovery

### Playwright

Use Playwright as the deterministic visible browser tool for discovery and verification.

Current behavior:

- launch visible Chrome or attach to an existing session
- search via a browser page
- extract likely job links from stable result selectors
- capture screenshots during verify and probe flows

Role in the new architecture:

- `Playwright` is a first-class tool the LangGraph agent may choose when deterministic browser automation is preferable

### browser-use

Use browser-use as the supervised browser tool for exploratory navigation and application-flow inspection.

Current behavior:

- real `BrowserSession` integration exists
- discovery currently runs through browser-use first
- if browser-use native search-page extraction is empty or unreliable, fallback to Playwright extraction

Known limitation:

- browser-use native extraction is not yet strong on generic search-result pages in this environment

Role in the new architecture:

- `browser-use` is a first-class tool the LangGraph agent may choose for supervised and exploratory browser work

## LinkedIn / Application Probing Policy

- User logs in manually.
- Use a visible Chrome session, profile, or CDP connection.
- LinkedIn is supervised.
- The agent may:
  - open job pages
  - click `Apply`
  - inspect stages
  - click intermediate navigation like `Next` or `Review`
  - fill safe dummy text into reversible text fields
- The agent must not:
  - upload files
  - accept legal attestations
  - confirm irreversible actions
  - click final submit or confirmation

## Configuration

Current browser-related env vars:

- `BROWSER_HEADED`
- `BROWSER_SLOW_MO_MS`
- `CHROME_EXECUTABLE_PATH`
- `CHROME_USER_DATA_DIR`
- `CHROME_PROFILE_DIRECTORY`
- `CHROME_CDP_URL`

Additional planned configuration:

- Chroma persistence path and collection naming for user-profile retrieval
- model configuration for the LangGraph agent and LangChain chat model

These are used to support:

- visible local Chrome launch
- persistent Chrome profile reuse
- CDP attachment to an already running browser
- local user-profile indexing and retrieval

## Persistence and Output Layout

Search results must be saved to disk, not only returned in memory.

The storage layout should preserve the company-folder concept:

- each company has its own folder
- that folder contains company info and related job artifacts

Persisted outputs should include:

- normalized company info
- discovered jobs for that company
- verification or probe evidence when available
- screenshots or referenced artifact paths when captured
- generated drafts related to that company or job when applicable

Drafting behavior:

- maintain an in-memory draft store for iterative updates
- support general document drafts
- support email drafts with:
  - subject
  - recipients if provided
  - body
- save drafts under the project storage layout rather than arbitrary working-directory paths

Folder naming and update behavior must be deterministic and safe for repeated runs.

## Verification Status

Verified in code:

- `uv run --offline ruff check .`
- `uv run --offline pytest`

Verified live:

- FastAPI server startup
- `/health`
- `/jobs/discover` with live Exa results
- Playwright live browser discovery
- browser-use live browser discovery with Playwright fallback

Not yet implemented from this plan:

- Chroma-backed user profiling and retrieval
- LangGraph agent tool-calling loop over `Exa`, `Playwright`, and `browser-use`
- persistence tools for search and draft artifacts
- drafting tools for documents and emails

## Next Milestones

1. Replace the current agent wrapper with a LangGraph agent tool-calling loop.
2. Add CV and profile ingestion plus Chroma indexing.
3. Add user-context retrieval tools.
4. Wrap `Exa`, `Playwright`, and `browser-use` as agent tools.
5. Add persistence tools for search, company, and job outputs.
6. Add drafting tools for documents and emails.
7. Add review and interrupt steps in LangGraph for supervised actions.
8. Expand direct site handlers and listing-page expansion logic.

## Assumptions

- `PLAN_CURRENT.md` is the controlling plan file for this implementation direction.
- Python `>=3.11` is the supported runtime for the active browser stack.
- The operator wants visible browser automation, not hidden headless workflows.
- The workflow starts with user-profile analysis and retrieval setup before job search.
- `Chroma` is the local vector store for user-context RAG in this phase.
- The first implementation includes user profiling, Chroma-backed retrieval, discovery and inspection tools, filesystem persistence tools, and drafting tools.
- Draft persistence uses the project storage layout rather than arbitrary working-directory writes.
- Email drafting is in scope; email sending is not.
- `browser-use` stays in the stack as a tool backend, not as the top-level agent framework.
- Existing tool backends and storage layout are reused where possible rather than rewritten from scratch.
- The deterministic `/jobs/discover` path remains supported for operators who want predictable behavior without agentic tool selection.
