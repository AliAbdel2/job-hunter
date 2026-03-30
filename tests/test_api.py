from fastapi.testclient import TestClient

from app.api.main import app
from app.domain.schemas.agent import AgentRunResponse
from app.domain.services.agent import AgentService
from app.domain.services.discovery import DiscoveryCoordinator
from app.tools.exa.discovery import ExaDiscoveryService

client = TestClient(app)


class FakeExaClient:
    def search_and_contents(self, query: str, num_results: int, **_: object):
        class Response:
            results = [
                type(
                    "ExaResult",
                    (),
                    {
                        "title": f"{query.title()} Job Opening {index}",
                        "url": f"https://jobs.example.com/job/{index}",
                        "text": "Apply now for this engineering job opening.",
                        "score": 0.9,
                        "author": None,
                    },
                )()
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


def fake_default() -> DiscoveryCoordinator:
    return DiscoveryCoordinator(
        exa=ExaDiscoveryService(client=FakeExaClient()),
        playwright=FakeBrowserDiscoveryService(),
        browser_use=FakeBrowserDiscoveryService(),
    )


class FakeAgentService:
    def index_profile(self, *, cv_text, user_profile):
        return {"profile_indexed": bool(cv_text), "profile_key": "test-profile", "tool_trace_entry": None}

    def retrieve_context(self, *, profile_key, task):
        return {"retrieved_context": [], "tool_trace_entry": None}

    def plan_action(self, *, task, model_name, retrieved_context, tool_trace, steps_taken, max_steps):
        return {"tool": "finalize", "args": {"message": "completed"}}

    def execute_action(self, *, action, task):
        return {
            "tool_trace_entry": {"tool": action["tool"], "result": {"message": "completed"}},
            "artifacts": [],
            "urls": [],
            "screenshots": [],
            "final_result": "completed",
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


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_discover_jobs() -> None:
    DiscoveryCoordinator.default = classmethod(lambda cls: fake_default())
    response = client.post(
        "/jobs/discover",
        json={"query": "python engineer", "source_mode": "hybrid", "max_results": 5},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["query"] == "python engineer"
    assert len(body["jobs"]) == 5


def test_run_agent() -> None:
    AgentService.default = classmethod(lambda cls: FakeAgentService())
    response = client.post(
        "/agent/run",
        json={"task": "Inspect the application steps", "cv_text": "Python engineer with backend focus"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["model_name"] == "google_gemini_2_5_flash"
    assert body["profile_indexed"] is True
