from pydantic import BaseModel, Field


class AgentRunRequest(BaseModel):
    task: str
    max_steps: int = Field(default=25, ge=1, le=100)
    model_name: str | None = None
    use_vision: bool | None = None
    use_thinking: bool | None = None
    cv_text: str | None = None
    cv_file_path: str | None = None
    user_profile: dict[str, str] = Field(default_factory=dict)
    user_profile_file_path: str | None = None


class AgentRunResponse(BaseModel):
    task: str
    model_name: str
    success: bool | None
    final_result: str | None
    steps: int
    urls: list[str | None] = Field(default_factory=list)
    screenshots: list[str] = Field(default_factory=list)
    profile_indexed: bool = False
    retrieved_context: list[dict[str, str]] = Field(default_factory=list)
    tool_trace: list[dict] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
