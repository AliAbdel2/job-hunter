from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from exa_py import Exa

from app.core.config import get_settings
from app.domain.schemas.job import JobCandidate


@dataclass(slots=True)
class ExaDiscoveryService:
    source_name = "exa"
    client: Exa | None = None
    job_indicators = (
        "job",
        "jobs",
        "career",
        "careers",
        "opening",
        "openings",
        "vacancy",
        "vacancies",
        "position",
        "positions",
        "role",
        "hiring",
        "apply",
        "easy apply",
    )
    profile_indicators = (
        "/in/",
        "/profile/",
        "/profiles/",
        "/people/",
        "connections",
        "followers",
        "portfolio",
        "resume",
        "curriculum vitae",
        "freelancer",
        "contractor profile",
    )

    def __post_init__(self) -> None:
        settings = get_settings()
        if self.client is None and settings.exa_api_key:
            self.client = Exa(api_key=settings.exa_api_key)

    def discover(self, query: str, limit: int) -> list[JobCandidate]:
        if self.client is None:
            raise RuntimeError("EXA_API_KEY is missing; cannot run Exa discovery.")

        response = self.client.search_and_contents(
            self._build_query(query),
            num_results=max(limit * 4, 12),
            use_autoprompt=True,
            type="auto",
            text={"max_characters": 2000},
            exclude_domains=["linkedin.com", "freelancermap.com"],
        )
        candidates = [
            self._to_candidate(result)
            for result in response.results
            if self._is_likely_job_result(result)
        ]
        return candidates[:limit]

    def _to_candidate(self, result: object) -> JobCandidate:
        title = getattr(result, "title", None) or "Untitled opportunity"
        url = result.url
        text = getattr(result, "text", "") or ""
        hostname = urlparse(url).hostname or "unknown-source"

        return JobCandidate(
            source=self.source_name,
            canonical_url=url,
            title=title,
            company_name=self._company_name_from_result(result, hostname),
            summary=text[:500] or None,
            evidence={
                "adapter": self.source_name,
                "hostname": hostname,
                "score": str(getattr(result, "score", "")),
            },
        )

    def _company_name_from_result(self, result: object, hostname: str) -> str:
        author = getattr(result, "author", None)
        if author:
            return str(author)
        return hostname.removeprefix("www.").split(".")[0].replace("-", " ").title()

    def _build_query(self, query: str) -> str:
        return f"{query} current job opening careers apply"

    def _is_likely_job_result(self, result: object) -> bool:
        url = result.url.lower()
        title = (getattr(result, "title", "") or "").lower()
        text = (getattr(result, "text", "") or "").lower()
        haystack = " ".join((url, title, text))

        if any(indicator in haystack for indicator in self.profile_indicators):
            return False

        if "linkedin.com/jobs/search" in url:
            return False

        return any(indicator in haystack for indicator in self.job_indicators)
