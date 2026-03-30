from typing import Literal, TypedDict


class WorkflowState(TypedDict, total=False):
    query: str
    source_mode: Literal["exa", "playwright", "browser_use", "hybrid"]
    jobs: list[dict]
    status: str


class AgentWorkflowState(TypedDict, total=False):
    task: str
    model_name: str | None
    max_steps: int
    use_vision: bool | None
    use_thinking: bool | None
    cv_text: str | None
    cv_file_path: str | None
    user_profile: dict[str, str]
    user_profile_file_path: str | None
    profile_key: str | None
    profile_indexed: bool
    retrieved_context: list[dict[str, str]]
    tool_trace: list[dict]
    artifacts: list[str]
    urls: list[str | None]
    screenshots: list[str]
    pending_action: dict
    last_jobs: list[dict]
    draft_state: dict
    final_result: str | None
    steps_taken: int
    result: dict
    status: str
