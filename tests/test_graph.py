from types import SimpleNamespace

from app.domain.services.discovery import DiscoveryCoordinator
from app.graph.graph import graph
from app.tools.exa.discovery import ExaDiscoveryService


class FakeExaClient:
    def search_and_contents(self, query: str, num_results: int, **_: object):
        class Response:
            results = [
                SimpleNamespace(
                    title=f"{query.title()} Job Opening {index}",
                    url=f"https://jobs.example.com/job/{index}",
                    text="Apply now for this engineering job opening.",
                    score=0.8,
                    author=None,
                )
                for index in range(1, num_results + 1)
            ]

        return Response()


def test_graph_runs_discovery() -> None:
    DiscoveryCoordinator.default = classmethod(
        lambda cls: DiscoveryCoordinator(
            exa=ExaDiscoveryService(client=FakeExaClient()),
            playwright=None,
            browser_use=None,
        )
    )
    result = graph.invoke(
        {"query": "backend engineer", "source_mode": "exa"},
        config={"configurable": {"thread_id": "test-thread"}},
    )
    assert result["status"] == "discovered"
    assert len(result["jobs"]) == 10
