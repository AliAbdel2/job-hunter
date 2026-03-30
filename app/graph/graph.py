from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.graph.nodes.discovery import run_discovery
from app.graph.state import WorkflowState

builder = StateGraph(WorkflowState)
builder.add_node("run_discovery", run_discovery)
builder.add_edge(START, "run_discovery")
builder.add_edge("run_discovery", END)

graph = builder.compile(checkpointer=InMemorySaver())
