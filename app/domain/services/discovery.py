from __future__ import annotations

import logging
from dataclasses import dataclass

from app.domain.schemas.job import JobCandidate, JobDiscoveryRequest, JobDiscoveryResponse
from app.tools.browser.browser_use import BrowserUseDiscoveryService
from app.tools.browser.playwright import PlaywrightDiscoveryService
from app.tools.exa.discovery import ExaDiscoveryService

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class DiscoveryCoordinator:
    exa: ExaDiscoveryService
    playwright: PlaywrightDiscoveryService
    browser_use: BrowserUseDiscoveryService

    @classmethod
    def default(cls) -> "DiscoveryCoordinator":
        return cls(
            exa=ExaDiscoveryService(),
            playwright=PlaywrightDiscoveryService(),
            browser_use=BrowserUseDiscoveryService(),
        )

    def discover(self, request: JobDiscoveryRequest) -> JobDiscoveryResponse:
        jobs: list[JobCandidate] = []
        if request.source_mode in {"exa", "hybrid"}:
            jobs.extend(self.exa.discover(request.query, request.max_results))
        if request.source_mode in {"playwright", "hybrid"}:
            jobs.extend(
                self._discover_adapter(
                    self.playwright.discover,
                    request.query,
                    request.max_results,
                    required=request.source_mode == "playwright",
                )
            )
        if request.source_mode in {"browser_use", "hybrid"}:
            jobs.extend(
                self._discover_adapter(
                    self.browser_use.discover,
                    request.query,
                    request.max_results,
                    required=request.source_mode == "browser_use",
                )
            )
        deduped = self._dedupe(jobs)[: request.max_results]
        return JobDiscoveryResponse(
            query=request.query,
            source_mode=request.source_mode,
            jobs=deduped,
        )

    def _dedupe(self, jobs: list[JobCandidate]) -> list[JobCandidate]:
        by_url: dict[str, JobCandidate] = {}
        for job in jobs:
            by_url[str(job.canonical_url)] = job
        return list(by_url.values())

    def _discover_adapter(
        self,
        discover_fn,
        query: str,
        limit: int,
        *,
        required: bool,
    ) -> list[JobCandidate]:
        try:
            return discover_fn(query, limit)
        except Exception:
            if required:
                raise
            logger.exception("Optional browser discovery adapter failed")
            return []
