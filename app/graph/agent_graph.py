from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.graph.nodes.agent import (
    execute_agent_action_node,
    finalize_agent_run_node,
    index_user_profile_node,
    plan_agent_action_node,
    retrieve_user_context_node,
)
from app.graph.state import AgentWorkflowState

builder = StateGraph(AgentWorkflowState)
builder.add_node("index_user_profile", index_user_profile_node)
builder.add_node("retrieve_user_context", retrieve_user_context_node)
builder.add_node("plan_agent_action", plan_agent_action_node)
builder.add_node("execute_agent_action", execute_agent_action_node)
builder.add_node("finalize_agent_run", finalize_agent_run_node)

builder.add_edge(START, "index_user_profile")
builder.add_edge("index_user_profile", "retrieve_user_context")
builder.add_edge("retrieve_user_context", "plan_agent_action")
builder.add_edge("plan_agent_action", "execute_agent_action")


def _after_execute(state: AgentWorkflowState) -> str:
    if state.get("status") == "completed":
        return "finalize"
    return "continue"


builder.add_conditional_edges(
    "execute_agent_action",
    _after_execute,
    {
        "continue": "plan_agent_action",
        "finalize": "finalize_agent_run",
    },
)
builder.add_edge("finalize_agent_run", END)

agent_graph = builder.compile(checkpointer=InMemorySaver())
