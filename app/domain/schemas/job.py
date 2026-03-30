from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class JobCandidate(BaseModel):
    source: str
    canonical_url: HttpUrl
    title: str
    company_name: str
    location: str | None = None
    summary: str | None = None
    evidence: dict[str, str] = Field(default_factory=dict)


class JobDiscoveryRequest(BaseModel):
    query: str
    source_mode: Literal["exa", "playwright", "browser_use", "hybrid"] = "hybrid"
    max_results: int = 10


class JobDiscoveryResponse(BaseModel):
    query: str
    source_mode: str
    jobs: list[JobCandidate]
