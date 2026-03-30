import json
from types import SimpleNamespace

from app.domain.schemas.agent import AgentRunRequest
from app.domain.services.agent import AgentService
from app.domain.services.agent_tools import AgentToolbox
from app.domain.services.discovery import DiscoveryCoordinator
from app.domain.services.profile_store import UserProfileStore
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
        return {
            "adapter": self.adapter_name,
            "url": url,
            "status": "verified",
            "title": "Job Page",
            "summary": "Verified page",
            "screenshot_path": "/tmp/test-shot.png",
        }

    def probe_application_flow(self, url: str) -> dict:
        return {
            "adapter": self.adapter_name,
            "url": url,
            "title": "Application Flow",
            "apply_clicked": True,
            "dummy_fields_filled": 1,
            "stop_reason": "final_submit_boundary",
            "screenshot_path": "/tmp/test-probe.png",
        }


def build_service() -> AgentService:
    toolbox = AgentToolbox(
        profile_store=UserProfileStore.default(),
        discovery=DiscoveryCoordinator(
            exa=ExaDiscoveryService(client=FakeExaClient()),
            playwright=FakeBrowserDiscoveryService(),
            browser_use=FakeBrowserDiscoveryService(),
        ),
    )
    return AgentService(settings=SimpleNamespace(agent_llm_model="test-model"), toolbox=toolbox)


def test_agent_search_indexes_profile_and_saves_artifacts() -> None:
    service = build_service()
    response = service.run_task(
        AgentRunRequest(
            task="search for backend engineer switzerland",
            cv_text="Backend engineer with Python and API experience in Switzerland.",
            user_profile={"preferred_roles": "backend engineer", "location": "Switzerland"},
        )
    )

    assert response.success is True
    assert response.profile_indexed is True
    assert response.retrieved_context
    assert any(step["tool"] == "exa_search_jobs" for step in response.tool_trace)
    assert response.artifacts
    assert any(path.endswith("search_results.json") for path in response.artifacts)
    assert any(path.endswith("company.json") for path in response.artifacts)
    assert any(path.endswith(".json") and "job-opening" in path for path in response.artifacts)
    assert any(url and url.startswith("https://jobs.example.com/job/") for url in response.urls)


def test_agent_can_create_and_save_email_draft() -> None:
    service = build_service()
    response = service.run_task(
        AgentRunRequest(task="Draft an email to a recruiter about a backend engineer role")
    )

    assert response.success is True
    assert response.final_result == "Created and saved an email draft."
    assert any(step["tool"] == "update_email_draft" for step in response.tool_trace)
    assert response.artifacts and response.artifacts[0].endswith(".json")


def test_toolbox_exposes_langchain_tools_list() -> None:
    service = build_service()
    tools = service.toolbox.get_langchain_tools()

    assert isinstance(tools, list)


def test_agent_can_search_then_verify_then_draft_email() -> None:
    service = build_service()
    response = service.run_task(
        AgentRunRequest(
            task="Search for backend engineer jobs, verify the top result, then draft an email to the recruiter",
            cv_text="Backend engineer with FastAPI and PostgreSQL experience.",
            user_profile={"preferred_roles": "backend engineer"},
            max_steps=8,
        )
    )

    tool_names = [step["tool"] for step in response.tool_trace]

    assert "exa_search_jobs" in tool_names
    assert "playwright_verify_job" in tool_names
    assert "update_email_draft" in tool_names
    assert "save_email_draft" in tool_names
    assert response.artifacts


def test_agent_can_load_cv_and_profile_from_files(tmp_path) -> None:
    cv_path = tmp_path / "cv.txt"
    profile_path = tmp_path / "profile.json"
    cv_path.write_text("Python backend engineer with FastAPI and SQL experience.", encoding="utf-8")
    profile_path.write_text(
        json.dumps({"preferred_roles": "backend engineer", "location": "Zurich"}),
        encoding="utf-8",
    )

    service = build_service()
    response = service.run_task(
        AgentRunRequest(
            task="search for backend engineer jobs in zurich",
            cv_file_path=str(cv_path),
            user_profile_file_path=str(profile_path),
        )
    )

    assert response.success is True
    assert response.profile_indexed is True
    assert response.retrieved_context
    assert any(step["tool"] == "index_user_profile" for step in response.tool_trace)
