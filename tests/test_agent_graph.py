from app.domain.schemas.agent import AgentRunResponse
from app.domain.services.agent import AgentService
from app.graph.agent_graph import agent_graph


class FakeAgentService:
    def index_profile(self, *, cv_text, user_profile):
        return {"profile_indexed": False, "profile_key": None, "tool_trace_entry": None}

    def retrieve_context(self, *, profile_key, task):
        return {"retrieved_context": [], "tool_trace_entry": None}

    def plan_action(self, *, task, model_name, retrieved_context, tool_trace, steps_taken, max_steps):
        return {"tool": "finalize", "args": {"message": "langgraph-completed"}}

    def execute_action(self, *, action, task):
        return {
            "tool_trace_entry": {"tool": "finalize", "result": {"message": "langgraph-completed"}},
            "artifacts": [],
            "urls": ["https://example.com"],
            "screenshots": [],
            "final_result": "langgraph-completed",
        }

    def build_response(
        self,
        *,
        task,
        model_name,
        profile_indexed,
        retrieved_context,
        tool_trace,
        artifacts,
        urls,
        screenshots,
        final_result,
    ):
        return AgentRunResponse(
            task=task,
            model_name="google_gemini_2_5_flash",
            success=True,
            final_result=final_result,
            steps=len(tool_trace),
            urls=urls,
            screenshots=screenshots,
            profile_indexed=profile_indexed,
            retrieved_context=retrieved_context,
            tool_trace=tool_trace,
            artifacts=artifacts,
        )


def test_agent_graph_runs_agent_node() -> None:
    AgentService.default = classmethod(lambda cls: FakeAgentService())
    result = agent_graph.invoke(
        {"task": "Inspect the job page", "max_steps": 5},
        config={"configurable": {"thread_id": "agent-test"}},
    )
    assert result["status"] == "completed"
    assert result["result"]["final_result"] == "langgraph-completed"
