from types import SimpleNamespace

from app.domain.schemas.job import JobDiscoveryRequest
from app.domain.services.discovery import DiscoveryCoordinator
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


class FakeBrowserDiscoveryService:
    adapter_name = "fake_browser"

    def attach(self, session_context) -> None:
        return None

    def discover(self, query: str, limit: int):
        return []

    def verify_job_posting(self, url: str) -> dict:
        return {"adapter": self.adapter_name, "url": url, "status": "verified"}

    def probe_application_flow(self, url: str) -> dict:
        return {"adapter": self.adapter_name, "url": url, "stop_reason": "final_submit_boundary"}


def test_hybrid_discovery_dedupes_and_limits() -> None:
    coordinator = DiscoveryCoordinator(
        exa=ExaDiscoveryService(client=FakeExaClient()),
        playwright=FakeBrowserDiscoveryService(),
        browser_use=FakeBrowserDiscoveryService(),
    )
    response = coordinator.discover(
        JobDiscoveryRequest(query="data engineer", source_mode="hybrid", max_results=4)
    )
    assert response.source_mode == "hybrid"
    assert len(response.jobs) == 4
    assert len({str(job.canonical_url) for job in response.jobs}) == 4


def test_browser_use_discovery_path() -> None:
    coordinator = DiscoveryCoordinator(
        exa=ExaDiscoveryService(client=FakeExaClient()),
        playwright=FakeBrowserDiscoveryService(),
        browser_use=FakeBrowserDiscoveryService(),
    )
    response = coordinator.discover(
        JobDiscoveryRequest(query="ml engineer", source_mode="browser_use", max_results=2)
    )
    assert response.jobs == []


def test_exa_discovery_maps_live_result_shape() -> None:
    service = ExaDiscoveryService(client=object())

    result = service._to_candidate(
        SimpleNamespace(
            title="Backend Engineer",
            url="https://jobs.example.com/backend-engineer",
            text="Build APIs and data pipelines.",
            score=0.91,
            author=None,
        )
    )

    assert result.source == "exa"
    assert str(result.canonical_url) == "https://jobs.example.com/backend-engineer"
    assert result.company_name == "Jobs"
    assert result.summary == "Build APIs and data pipelines."


def test_exa_discovery_filters_non_job_results() -> None:
    class MixedClient:
        def search_and_contents(self, query: str, num_results: int, **_: object):
            class Response:
                results = [
                    SimpleNamespace(
                        title="Senior Python Engineer Job Opening",
                        url="https://company.example.com/careers/python-engineer",
                        text="Apply now for this backend engineering role.",
                        score=0.9,
                        author=None,
                    ),
                    SimpleNamespace(
                        title="Reto Tschuppert | Senior Software Engineer in Python",
                        url="https://linkedin.com/in/reto-tschuppert-24823b1a5",
                        text="190 followers and 190 connections.",
                        score=0.6,
                        author=None,
                    ),
                    SimpleNamespace(
                        title="Python Developer jobs in Switzerland - LinkedIn",
                        url="https://www.linkedin.com/jobs/search/?keywords=Python+Developer",
                        text="Search results page for jobs in Switzerland.",
                        score=0.5,
                        author=None,
                    ),
                ]

            return Response()

    service = ExaDiscoveryService(client=MixedClient())
    results = service.discover("python engineer switzerland", 3)

    assert len(results) == 1
    assert str(results[0].canonical_url) == "https://company.example.com/careers/python-engineer"
