from app.domain.schemas.job import JobDiscoveryRequest
from app.domain.services.discovery import DiscoveryCoordinator
from app.graph.state import WorkflowState


def run_discovery(state: WorkflowState) -> WorkflowState:
    coordinator = DiscoveryCoordinator.default()
    response = coordinator.discover(
        JobDiscoveryRequest(
            query=state["query"],
            source_mode=state.get("source_mode", "hybrid"),
            max_results=10,
        )
    )
    return {
        "jobs": [job.model_dump(mode="json") for job in response.jobs],
        "status": "discovered",
    }
