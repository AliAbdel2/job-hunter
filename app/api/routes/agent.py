from uuid import uuid4

from fastapi import APIRouter

from app.domain.schemas.agent import AgentRunRequest, AgentRunResponse
from app.graph.agent_graph import agent_graph

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/run", response_model=AgentRunResponse)
def run_agent(request: AgentRunRequest) -> AgentRunResponse:
    result = agent_graph.invoke(
        {
            "task": request.task,
            "max_steps": request.max_steps,
            "model_name": request.model_name,
            "use_vision": request.use_vision,
            "use_thinking": request.use_thinking,
            "cv_text": request.cv_text,
            "cv_file_path": request.cv_file_path,
            "user_profile": request.user_profile,
            "user_profile_file_path": request.user_profile_file_path,
        },
        config={"configurable": {"thread_id": f"agent-{uuid4()}"}},
    )
    return AgentRunResponse.model_validate(result["result"])
