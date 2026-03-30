from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from app.domain.services.discovery import DiscoveryCoordinator
from app.domain.services.drafts import DraftStore
from app.domain.services.profile_store import UserProfileStore
from app.domain.schemas.job import JobCandidate
from app.storage.files import company_dir, run_dir, slugify


@dataclass(slots=True)
class AgentToolbox:
    profile_store: UserProfileStore
    discovery: DiscoveryCoordinator
    drafts: DraftStore = field(default_factory=DraftStore)
    last_jobs: list[dict] = field(default_factory=list)

    @classmethod
    def default(cls) -> "AgentToolbox":
        return cls(
            profile_store=UserProfileStore.default(),
            discovery=DiscoveryCoordinator.default(),
        )

    def hydrate_state(self, runtime_state: dict | None) -> None:
        runtime_state = runtime_state or {}
        self.last_jobs = list(runtime_state.get("last_jobs", []))
        self.drafts.hydrate(runtime_state.get("draft_state"))

    def export_state(self) -> dict[str, object]:
        return {
            "last_jobs": self.last_jobs,
            "draft_state": self.drafts.snapshot(),
        }

    def index_user_profile(self, cv_text: str | None, user_metadata: dict[str, str]) -> dict:
        return self.profile_store.index(cv_text=cv_text, user_metadata=user_metadata)

    def retrieve_user_context(self, profile_key: str, query: str, limit: int = 3) -> list[dict[str, str]]:
        return self.profile_store.retrieve(profile_key=profile_key, query=query, limit=limit)

    def exa_search_jobs(self, query: str, limit: int) -> list[dict]:
        self.last_jobs = self._jobs_to_dicts(self.discovery.exa.discover(query, limit))
        return self.last_jobs

    def playwright_discover_jobs(self, query: str, limit: int) -> list[dict]:
        self.last_jobs = self._jobs_to_dicts(self.discovery.playwright.discover(query, limit))
        return self.last_jobs

    def playwright_verify_job(self, url: str) -> dict:
        return self.discovery.playwright.verify_job_posting(url)

    def browser_use_discover_jobs(self, query: str, limit: int) -> list[dict]:
        self.last_jobs = self._jobs_to_dicts(self.discovery.browser_use.discover(query, limit))
        return self.last_jobs

    def browser_use_verify_job(self, url: str) -> dict:
        return self.discovery.browser_use.verify_job_posting(url)

    def browser_use_probe_application(self, url: str) -> dict:
        return self.discovery.browser_use.probe_application_flow(url)

    def save_search_results(self, run_id: str, jobs: list[dict]) -> dict[str, str]:
        path = run_dir(run_id) / "search_results.json"
        path.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
        artifact_paths = [str(path)]
        grouped_jobs: dict[str, list[dict]] = {}
        for job in jobs:
            company_name = str(job.get("company_name", "unknown-company"))
            grouped_jobs.setdefault(company_name, []).append(job)

        for company_name, company_jobs in grouped_jobs.items():
            company_payload = {
                "company_name": company_name,
                "sources": sorted({str(job.get("source", "unknown")) for job in company_jobs}),
                "job_count": len(company_jobs),
            }
            company_result = self.save_company_folder(company_name, company_payload, company_jobs)
            artifact_paths.extend(company_result["artifacts"])
            for job in company_jobs:
                job_result = self.save_job_artifact(job, company_result["path"])
                artifact_paths.append(job_result["path"])

        return {"path": str(path), "run_id": run_id, "artifacts": artifact_paths}

    def execute(self, tool_name: str, args: dict) -> object:
        if tool_name == "exa_search_jobs":
            return self.exa_search_jobs(args["query"], args.get("limit", 10))
        if tool_name == "playwright_discover_jobs":
            return self.playwright_discover_jobs(args["query"], args.get("limit", 10))
        if tool_name == "playwright_verify_job":
            return self.playwright_verify_job(args["url"])
        if tool_name == "browser_use_discover_jobs":
            return self.browser_use_discover_jobs(args["query"], args.get("limit", 10))
        if tool_name == "browser_use_verify_job":
            return self.browser_use_verify_job(args["url"])
        if tool_name == "browser_use_probe_application":
            return self.browser_use_probe_application(args["url"])
        if tool_name == "save_search_results":
            return self.save_search_results(args["run_id"], args.get("jobs", self.last_jobs))
        if tool_name == "save_company_folder":
            return self.save_company_folder(
                args["company_name"],
                args.get("company_payload", {}),
                args.get("jobs", self.last_jobs),
            )
        if tool_name == "save_job_artifact":
            return self.save_job_artifact(args["job_payload"], args.get("folder_path"))
        if tool_name == "update_document":
            return self.update_document(args["content"])
        if tool_name == "save_document":
            return self.save_document(args["filename"])
        if tool_name == "update_email_draft":
            return self.update_email_draft(
                args["content"],
                subject=args.get("subject"),
                recipients=args.get("recipients"),
            )
        if tool_name == "save_email_draft":
            return self.save_email_draft(args["filename"])
        if tool_name == "finalize":
            return {"message": args["message"]}
        raise ValueError(f"Unsupported tool: {tool_name}")

    def save_company_folder(self, company_name: str, company_payload: dict, jobs: list[dict]) -> dict[str, str]:
        folder = company_dir(company_name)
        company_path = folder / "company.json"
        jobs_path = folder / "jobs.json"
        company_path.write_text(json.dumps(company_payload, indent=2), encoding="utf-8")
        jobs_path.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
        return {
            "path": str(folder),
            "company_name": company_name,
            "artifacts": [str(company_path), str(jobs_path)],
        }

    def save_job_artifact(self, job_payload: dict, folder_path: str | None = None) -> dict[str, str]:
        if folder_path:
            folder = Path(folder_path)
            folder.mkdir(parents=True, exist_ok=True)
        else:
            folder = run_dir(f"job-{uuid4().hex[:8]}")
        filename = f"{slugify(job_payload.get('title', 'job'))}.json"
        path = folder / filename
        path.write_text(json.dumps(job_payload, indent=2), encoding="utf-8")
        return {"path": str(path)}

    def update_document(self, content: str) -> dict[str, str]:
        return self.drafts.update_document(content)

    def save_document(self, filename: str) -> dict[str, str]:
        return self.drafts.save_document(filename)

    def update_email_draft(
        self,
        content: str,
        *,
        subject: str | None = None,
        recipients: list[str] | None = None,
    ) -> dict[str, object]:
        return self.drafts.update_email_draft(
            content,
            subject=subject,
            recipients=recipients,
        )

    def save_email_draft(self, filename: str) -> dict[str, str]:
        return self.drafts.save_email_draft(filename)

    def get_langchain_tools(self) -> list[object]:
        try:
            from langchain_core.tools import StructuredTool
        except Exception:
            return []

        return [
            StructuredTool.from_function(
                func=self.index_user_profile,
                name="index_user_profile",
                description="Index CV text and structured user metadata for later retrieval.",
            ),
            StructuredTool.from_function(
                func=self.retrieve_user_context,
                name="retrieve_user_context",
                description="Retrieve grounded user context from the indexed profile store.",
            ),
            StructuredTool.from_function(
                func=self.exa_search_jobs,
                name="exa_search_jobs",
                description="Search jobs through Exa and return normalized job candidates.",
            ),
            StructuredTool.from_function(
                func=self.playwright_discover_jobs,
                name="playwright_discover_jobs",
                description="Use Playwright to discover job postings via browser automation.",
            ),
            StructuredTool.from_function(
                func=self.playwright_verify_job,
                name="playwright_verify_job",
                description="Open and verify a job page with Playwright.",
            ),
            StructuredTool.from_function(
                func=self.browser_use_discover_jobs,
                name="browser_use_discover_jobs",
                description="Use browser-use to discover job postings in a supervised browser session.",
            ),
            StructuredTool.from_function(
                func=self.browser_use_verify_job,
                name="browser_use_verify_job",
                description="Open and verify a job page with browser-use.",
            ),
            StructuredTool.from_function(
                func=self.browser_use_probe_application,
                name="browser_use_probe_application",
                description="Inspect an application flow without final submission.",
            ),
            StructuredTool.from_function(
                func=self.save_search_results,
                name="save_search_results",
                description="Persist search results for a run under the storage layout.",
            ),
            StructuredTool.from_function(
                func=self.save_company_folder,
                name="save_company_folder",
                description="Persist company information and related jobs into the company folder.",
            ),
            StructuredTool.from_function(
                func=self.save_job_artifact,
                name="save_job_artifact",
                description="Persist a single normalized job artifact to disk.",
            ),
            StructuredTool.from_function(
                func=self.update_document,
                name="update_document",
                description="Update the current document draft in memory.",
            ),
            StructuredTool.from_function(
                func=self.save_document,
                name="save_document",
                description="Save the current document draft to disk.",
            ),
            StructuredTool.from_function(
                func=self.update_email_draft,
                name="update_email_draft",
                description="Update the current email draft in memory.",
            ),
            StructuredTool.from_function(
                func=self.save_email_draft,
                name="save_email_draft",
                description="Save the current email draft to disk.",
            ),
        ]

    def tool_names(self) -> list[str]:
        tools = self.get_langchain_tools()
        if tools:
            return [tool.name for tool in tools]
        return [
            "index_user_profile",
            "retrieve_user_context",
            "exa_search_jobs",
            "playwright_discover_jobs",
            "playwright_verify_job",
            "browser_use_discover_jobs",
            "browser_use_verify_job",
            "browser_use_probe_application",
            "save_search_results",
            "save_company_folder",
            "save_job_artifact",
            "update_document",
            "save_document",
            "update_email_draft",
            "save_email_draft",
            "finalize",
        ]

    def _jobs_to_dicts(self, jobs: list[JobCandidate]) -> list[dict]:
        return [job.model_dump(mode="json") for job in jobs]
