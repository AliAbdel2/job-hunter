from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(slots=True)
class AgentPlanner:
    model_name: str

    def choose_action(
        self,
        *,
        task: str,
        retrieved_context: list[dict[str, str]],
        tool_trace: list[dict],
        steps_taken: int,
        max_steps: int,
        available_tools: list[str],
    ) -> dict:
        llm_choice = self._choose_action_with_langchain(
            task=task,
            retrieved_context=retrieved_context,
            tool_trace=tool_trace,
            steps_taken=steps_taken,
            max_steps=max_steps,
            available_tools=available_tools,
        )
        if llm_choice is not None:
            return llm_choice

        if steps_taken >= max_steps:
            return {
                "tool": "finalize",
                "args": {"message": "Stopped after reaching the configured step limit."},
            }

        lowered = task.lower()
        has_search_intent = any(keyword in lowered for keyword in ("search", "discover", "find jobs", "find "))
        needs_email = "email" in lowered or "outreach" in lowered
        needs_document = "draft" in lowered or "document" in lowered
        needs_verification = any(keyword in lowered for keyword in ("verify", "inspect", "review", "probe", "apply"))

        if has_search_intent and not self._has_any_search(tool_trace):
            search_tool = self._choose_search_tool(task)
            return {"tool": search_tool, "args": {"query": self._search_query(task), "limit": 10}}

        if has_search_intent and needs_verification and not self._has_any_verification(tool_trace):
            top_url = self._best_search_url(tool_trace, task, retrieved_context)
            if top_url:
                if "probe" in lowered or "apply" in lowered:
                    return {"tool": "browser_use_probe_application", "args": {"url": top_url}}
                if "browser-use" in lowered:
                    return {"tool": "browser_use_verify_job", "args": {"url": top_url}}
                return {"tool": "playwright_verify_job", "args": {"url": top_url}}

        if has_search_intent and not self._already_saved_results(tool_trace):
            return {"tool": "save_search_results", "args": {"run_id": "agent-run"}}

        if needs_email and not self._has_tool(tool_trace, "update_email_draft"):
            return {
                "tool": "update_email_draft",
                "args": {
                    "content": self._email_body(task, retrieved_context),
                    "subject": "Job outreach draft",
                    "recipients": [],
                },
            }
        if needs_email and not self._has_tool(tool_trace, "save_email_draft"):
            return {"tool": "save_email_draft", "args": {"filename": "agent-email-draft"}}

        if needs_document and not self._has_tool(tool_trace, "update_document"):
            return {
                "tool": "update_document",
                "args": {"content": self._document_body(task, retrieved_context)},
            }
        if needs_document and not self._has_tool(tool_trace, "save_document"):
            return {"tool": "save_document", "args": {"filename": "agent-document-draft"}}

        if self._already_saved_draft(tool_trace):
            return {"tool": "finalize", "args": {"message": "Draft completed and saved."}}

        if self._already_saved_results(tool_trace):
            return {"tool": "finalize", "args": {"message": "Search results collected and saved."}}

        if "email" in lowered:
            if not self._has_tool(tool_trace, "update_email_draft"):
                return {
                    "tool": "update_email_draft",
                    "args": {
                        "content": self._email_body(task, retrieved_context),
                        "subject": "Job outreach draft",
                        "recipients": [],
                    },
                }
            return {"tool": "save_email_draft", "args": {"filename": "agent-email-draft"}}

        if "draft" in lowered or "document" in lowered:
            if not self._has_tool(tool_trace, "update_document"):
                return {
                    "tool": "update_document",
                    "args": {"content": self._document_body(task, retrieved_context)},
                }
            return {"tool": "save_document", "args": {"filename": "agent-document-draft"}}

        url = self._extract_url(task)
        if url:
            if "probe" in lowered or "apply" in lowered:
                return {"tool": "browser_use_probe_application", "args": {"url": url}}
            if "browser-use" in lowered:
                return {"tool": "browser_use_verify_job", "args": {"url": url}}
            return {"tool": "playwright_verify_job", "args": {"url": url}}

        return {"tool": "finalize", "args": {"message": "No further actions required."}}

    def _choose_search_tool(self, task: str) -> str:
        lowered = task.lower()
        if "linkedin" in lowered or "browser-use" in lowered:
            return "browser_use_discover_jobs"
        if "browser" in lowered or "playwright" in lowered:
            return "playwright_discover_jobs"
        return "exa_search_jobs"

    def _search_query(self, task: str) -> str:
        lowered = task.lower()
        for prefix in ("search for", "discover", "find jobs for", "find"):
            if lowered.startswith(prefix):
                return task[len(prefix) :].strip() or task
        return task

    def _extract_url(self, task: str) -> str | None:
        for token in task.split():
            if token.startswith("http://") or token.startswith("https://"):
                return token.rstrip(".,)")
        return None

    def _email_body(self, task: str, context: list[dict[str, str]]) -> str:
        context_text = " ".join(item.get("content", "") for item in context[:2]).strip()
        if context_text:
            return f"{task}\n\nRelevant candidate context:\n{context_text}"
        return task

    def _document_body(self, task: str, context: list[dict[str, str]]) -> str:
        context_text = " ".join(item.get("content", "") for item in context[:2]).strip()
        if context_text:
            return f"{task}\n\nCandidate notes:\n{context_text}"
        return task

    def _has_tool(self, tool_trace: list[dict], tool_name: str) -> bool:
        return any(step.get("tool") == tool_name for step in tool_trace)

    def _has_any_search(self, tool_trace: list[dict]) -> bool:
        return any(
            step.get("tool") in {"exa_search_jobs", "playwright_discover_jobs", "browser_use_discover_jobs"}
            for step in tool_trace
        )

    def _already_saved_results(self, tool_trace: list[dict]) -> bool:
        return self._has_tool(tool_trace, "save_search_results")

    def _already_saved_draft(self, tool_trace: list[dict]) -> bool:
        return self._has_tool(tool_trace, "save_document") or self._has_tool(tool_trace, "save_email_draft")

    def _has_any_verification(self, tool_trace: list[dict]) -> bool:
        return any(
            step.get("tool") in {"playwright_verify_job", "browser_use_verify_job", "browser_use_probe_application"}
            for step in tool_trace
        )

    def _best_search_url(
        self,
        tool_trace: list[dict],
        task: str,
        retrieved_context: list[dict[str, str]],
    ) -> str | None:
        query_terms = self._scoring_terms(task, retrieved_context)
        best_url: str | None = None
        best_score = -1
        for step in tool_trace:
            if step.get("tool") in {"exa_search_jobs", "playwright_discover_jobs", "browser_use_discover_jobs"}:
                result = step.get("result", [])
                if isinstance(result, list):
                    for item in result:
                        if isinstance(item, dict) and item.get("canonical_url"):
                            haystack = " ".join(
                                [
                                    str(item.get("title", "")),
                                    str(item.get("company_name", "")),
                                    str(item.get("summary", "")),
                                ]
                            ).lower()
                            score = sum(1 for term in query_terms if term in haystack)
                            if score > best_score:
                                best_score = score
                                best_url = str(item["canonical_url"])
        return best_url

    def _scoring_terms(self, task: str, retrieved_context: list[dict[str, str]]) -> set[str]:
        raw = " ".join([task] + [item.get("content", "") for item in retrieved_context[:3]])
        words = {
            word.lower().strip(".,:;()[]{}!?")
            for word in raw.split()
            if len(word.strip(".,:;()[]{}!?")) >= 4
        }
        return {word for word in words if word}

    def _choose_action_with_langchain(
        self,
        *,
        task: str,
        retrieved_context: list[dict[str, str]],
        tool_trace: list[dict],
        steps_taken: int,
        max_steps: int,
        available_tools: list[str],
    ) -> dict | None:
        settings = get_settings()
        if not settings.google_api_key:
            return None

        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            from pydantic import BaseModel, Field
        except Exception:
            return None

        class PlannedAction(BaseModel):
            tool: str = Field()
            query: str | None = None
            url: str | None = None
            filename: str | None = None
            content: str | None = None
            subject: str | None = None

        supported_tools = available_tools

        model = ChatGoogleGenerativeAI(
            model=self._langchain_model_name(),
            google_api_key=settings.google_api_key,
            temperature=0,
        )
        structured = model.with_structured_output(PlannedAction)
        prompt = (
            "Choose the next tool for this job-hunter agent.\n"
            f"Task: {task}\n"
            f"Steps taken: {steps_taken}/{max_steps}\n"
            f"Available tools: {', '.join(supported_tools)}\n"
            f"Retrieved context: {retrieved_context}\n"
            f"Prior tool trace: {tool_trace}\n"
            "Return exactly one next action. Favor search tools for search tasks, "
            "verify/probe tools for URL inspection tasks, drafting tools for drafting tasks, "
            "and finalize when work is complete."
        )
        try:
            action = structured.invoke(prompt)
        except Exception:
            return None

        if action.tool not in supported_tools:
            return None

        args: dict[str, object] = {}
        if action.query:
            args["query"] = action.query
            args["limit"] = 10
        if action.url:
            args["url"] = action.url
        if action.filename:
            args["filename"] = action.filename
        if action.content:
            args["content"] = action.content
        if action.subject:
            args["subject"] = action.subject
        if action.tool == "save_search_results":
            args["run_id"] = "agent-run"
        if action.tool == "finalize":
            args["message"] = action.content or "Agent run completed."
        return {"tool": action.tool, "args": args}

    def _langchain_model_name(self) -> str:
        model = self.model_name
        if model.startswith("google_"):
            model = model.removeprefix("google_")
        return model.replace("_", "-")
