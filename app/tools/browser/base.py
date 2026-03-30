from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.entities.browser import BrowserSessionContext
from app.domain.schemas.job import JobCandidate


class BrowserAdapter(ABC):
    adapter_name: str

    @abstractmethod
    def attach(self, session_context: BrowserSessionContext | None) -> None:
        raise NotImplementedError

    @abstractmethod
    def discover(self, query: str, limit: int) -> list[JobCandidate]:
        raise NotImplementedError

    @abstractmethod
    def verify_job_posting(self, url: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    def probe_application_flow(self, url: str) -> dict:
        raise NotImplementedError
