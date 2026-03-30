from app.domain.services.agent import AgentService
from app.graph.state import AgentWorkflowState


def index_user_profile_node(state: AgentWorkflowState) -> AgentWorkflowState:
    service = AgentService.default()
    cv_text, user_profile = service.resolve_profile_inputs(
        cv_text=state.get("cv_text"),
        cv_file_path=state.get("cv_file_path"),
        user_profile=state.get("user_profile", {}),
        user_profile_file_path=state.get("user_profile_file_path"),
    )
    result = service.index_profile(
        cv_text=cv_text,
        user_profile=user_profile,
    )
    tool_trace = list(state.get("tool_trace", []))
    entry = result.get("tool_trace_entry")
    if entry:
        tool_trace.append(entry)
    return {
        "cv_text": cv_text,
        "user_profile": user_profile,
        "profile_indexed": result["profile_indexed"],
        "profile_key": result.get("profile_key"),
        "tool_trace": tool_trace,
    }


def retrieve_user_context_node(state: AgentWorkflowState) -> AgentWorkflowState:
    service = AgentService.default()
    result = service.retrieve_context(
        profile_key=state.get("profile_key"),
        task=state["task"],
    )
    tool_trace = list(state.get("tool_trace", []))
    entry = result.get("tool_trace_entry")
    if entry:
        tool_trace.append(entry)
    return {
        "retrieved_context": result["retrieved_context"],
        "tool_trace": tool_trace,
    }


def plan_agent_action_node(state: AgentWorkflowState) -> AgentWorkflowState:
    service = AgentService.default()
    action = service.plan_action(
        task=state["task"],
        model_name=state.get("model_name"),
        retrieved_context=state.get("retrieved_context", []),
        tool_trace=state.get("tool_trace", []),
        steps_taken=state.get("steps_taken", 0),
        max_steps=state.get("max_steps", 25),
    )
    return {"pending_action": action}


def execute_agent_action_node(state: AgentWorkflowState) -> AgentWorkflowState:
    service = AgentService.default()
    result = service.execute_action(
        action=state["pending_action"],
        task=state["task"],
        runtime_state={
            "last_jobs": state.get("last_jobs", []),
            "draft_state": state.get("draft_state", {}),
        },
    )
    tool_trace = list(state.get("tool_trace", []))
    tool_trace.append(result["tool_trace_entry"])
    artifacts = list(state.get("artifacts", [])) + result["artifacts"]
    urls = list(state.get("urls", [])) + result["urls"]
    screenshots = list(state.get("screenshots", [])) + result["screenshots"]
    return {
        "tool_trace": tool_trace,
        "artifacts": artifacts,
        "urls": urls,
        "screenshots": screenshots,
        "last_jobs": result["runtime_state"].get("last_jobs", []),
        "draft_state": result["runtime_state"].get("draft_state", {}),
        "steps_taken": state.get("steps_taken", 0) + 1,
        "final_result": result.get("final_result"),
        "status": "completed" if result.get("final_result") else "running",
    }


def finalize_agent_run_node(state: AgentWorkflowState) -> AgentWorkflowState:
    service = AgentService.default()
    response = service.build_response(
        task=state["task"],
        model_name=state.get("model_name"),
        profile_indexed=state.get("profile_indexed", False),
        retrieved_context=state.get("retrieved_context", []),
        tool_trace=state.get("tool_trace", []),
        artifacts=state.get("artifacts", []),
        urls=state.get("urls", []),
        screenshots=state.get("screenshots", []),
        final_result=state.get("final_result"),
    )
    return {"result": response.model_dump(mode="json"), "status": "completed"}
