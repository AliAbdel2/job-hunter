from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.domain.schemas.agent import AgentRunRequest
from app.core.config import get_settings
from app.domain.schemas.agent import AgentRunResponse
from app.domain.services.agent_planner import AgentPlanner
from app.domain.services.agent_tools import AgentToolbox


@dataclass(slots=True)
class AgentService:
    settings: object
    toolbox: AgentToolbox

    @classmethod
    def default(cls) -> "AgentService":
        return cls(settings=get_settings(), toolbox=AgentToolbox.default())

    def run_task(self, request: AgentRunRequest) -> AgentRunResponse:
        cv_text, user_profile = self.resolve_profile_inputs(
            cv_text=request.cv_text,
            cv_file_path=request.cv_file_path,
            user_profile=request.user_profile,
            user_profile_file_path=request.user_profile_file_path,
        )
        index_result = self.index_profile(cv_text=cv_text, user_profile=user_profile)
        tool_trace: list[dict] = []
        if index_result.get("tool_trace_entry"):
            tool_trace.append(index_result["tool_trace_entry"])

        retrieve_result = self.retrieve_context(
            profile_key=index_result.get("profile_key"),
            task=request.task,
        )
        if retrieve_result.get("tool_trace_entry"):
            tool_trace.append(retrieve_result["tool_trace_entry"])

        artifacts: list[str] = []
        urls: list[str | None] = []
        screenshots: list[str] = []
        final_result: str | None = None
        steps_taken = 0
        runtime_state = {"last_jobs": [], "draft_state": {}}

        while final_result is None and steps_taken < request.max_steps:
            action = self.plan_action(
                task=request.task,
                model_name=request.model_name,
                retrieved_context=retrieve_result["retrieved_context"],
                tool_trace=tool_trace,
                steps_taken=steps_taken,
                max_steps=request.max_steps,
            )
            execution = self.execute_action(
                action=action,
                task=request.task,
                runtime_state=runtime_state,
            )
            tool_trace.append(execution["tool_trace_entry"])
            artifacts.extend(execution["artifacts"])
            urls.extend(execution["urls"])
            screenshots.extend(execution["screenshots"])
            final_result = execution["final_result"]
            runtime_state = execution["runtime_state"]
            steps_taken += 1

        return self.build_response(
            task=request.task,
            model_name=request.model_name,
            profile_indexed=index_result["profile_indexed"],
            retrieved_context=retrieve_result["retrieved_context"],
            tool_trace=tool_trace,
            artifacts=artifacts,
            urls=urls,
            screenshots=screenshots,
            final_result=final_result,
        )

    def index_profile(self, *, cv_text: str | None, user_profile: dict[str, str]) -> dict:
        if not cv_text and not user_profile:
            return {"profile_indexed": False, "profile_key": None}
        indexed = self.toolbox.index_user_profile(cv_text, user_profile)
        return {
            "profile_indexed": True,
            "profile_key": indexed["profile_key"],
            "tool_trace_entry": {
                "tool": "index_user_profile",
                "result": {"profile_key": indexed["profile_key"]},
            },
        }

    def retrieve_context(self, *, profile_key: str | None, task: str) -> dict:
        if not profile_key:
            return {"retrieved_context": [], "tool_trace_entry": None}
        retrieved = self.toolbox.retrieve_user_context(profile_key, task, limit=3)
        return {
            "retrieved_context": retrieved,
            "tool_trace_entry": {
                "tool": "retrieve_user_context",
                "result": {"hits": len(retrieved)},
            },
        }

    def plan_action(
        self,
        *,
        task: str,
        model_name: str | None,
        retrieved_context: list[dict[str, str]],
        tool_trace: list[dict],
        steps_taken: int,
        max_steps: int,
    ) -> dict:
        planner = AgentPlanner(model_name or self.settings.agent_llm_model)
        return planner.choose_action(
            task=task,
            retrieved_context=retrieved_context,
            tool_trace=tool_trace,
            steps_taken=steps_taken,
            max_steps=max_steps,
            available_tools=self.toolbox.tool_names(),
        )

    def resolve_profile_inputs(
        self,
        *,
        cv_text: str | None,
        cv_file_path: str | None,
        user_profile: dict[str, str],
        user_profile_file_path: str | None,
    ) -> tuple[str | None, dict[str, str]]:
        resolved_cv_text = cv_text
        resolved_user_profile = dict(user_profile)

        if not resolved_cv_text and cv_file_path:
            resolved_cv_text = Path(cv_file_path).read_text(encoding="utf-8")

        if user_profile_file_path:
            file_profile = self._load_user_profile_file(user_profile_file_path)
            resolved_user_profile = {**file_profile, **resolved_user_profile}

        return resolved_cv_text, resolved_user_profile

    def execute_action(self, *, action: dict, task: str, runtime_state: dict | None = None) -> dict:
        tool_name = action["tool"]
        args = dict(action.get("args", {}))
        self.toolbox.hydrate_state(runtime_state)

        if tool_name == "save_search_results" and "jobs" not in args:
            args["jobs"] = self.toolbox.last_jobs

        result = self.toolbox.execute(tool_name, args)

        artifacts: list[str] = []
        urls: list[str | None] = []
        screenshots: list[str] = []
        final_result: str | None = None

        if tool_name in {"exa_search_jobs", "playwright_discover_jobs", "browser_use_discover_jobs"}:
            urls = [item.get("canonical_url") for item in result if isinstance(item, dict)]
        elif isinstance(result, dict):
            if result.get("path"):
                artifacts.append(result["path"])
            if result.get("artifacts"):
                artifacts.extend(
                    [str(path) for path in result["artifacts"] if str(path) not in artifacts]
                )
            if result.get("url"):
                urls.append(result["url"])
            if result.get("screenshot_path"):
                screenshots.append(result["screenshot_path"])
                artifacts.append(result["screenshot_path"])
            if tool_name == "finalize":
                final_result = result["message"]

        return {
            "tool_trace_entry": {"tool": tool_name, "result": result},
            "artifacts": artifacts,
            "urls": urls,
            "screenshots": screenshots,
            "final_result": final_result,
            "runtime_state": self.toolbox.export_state(),
        }

    def build_response(
        self,
        *,
        task: str,
        model_name: str | None,
        profile_indexed: bool,
        retrieved_context: list[dict[str, str]],
        tool_trace: list[dict],
        artifacts: list[str],
        urls: list[str | None],
        screenshots: list[str],
        final_result: str | None,
    ) -> AgentRunResponse:
        return AgentRunResponse(
            task=task,
            model_name=model_name or self.settings.agent_llm_model,
            success=True,
            final_result=final_result or "Agent run completed.",
            steps=len(tool_trace),
            urls=urls,
            screenshots=screenshots,
            profile_indexed=profile_indexed,
            retrieved_context=retrieved_context,
            tool_trace=tool_trace,
            artifacts=artifacts,
        )

    def _load_user_profile_file(self, path: str) -> dict[str, str]:
        content = Path(path).read_text(encoding="utf-8")
        if path.endswith(".json"):
            payload = json.loads(content)
            return {str(key): str(value) for key, value in payload.items()}
        return {"profile_notes": content}
