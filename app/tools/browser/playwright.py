from __future__ import annotations

import re
from contextlib import contextmanager
from urllib.parse import quote_plus, urljoin

from playwright.sync_api import Browser, BrowserContext, sync_playwright

from app.domain.entities.browser import BrowserSessionContext
from app.domain.schemas.job import JobCandidate
from app.tools.browser.base import BrowserAdapter
from app.tools.browser.common import (
    build_search_url,
    company_name_from_url,
    extract_job_candidates_from_page,
    safe_fill_dummy_fields,
    screenshot_path,
)
from app.tools.browser.session import launch_arguments, path_or_none, resolve_session_context


class PlaywrightDiscoveryService(BrowserAdapter):
    adapter_name = "playwright"
    swissdevjobs_technology_map = {
        "python": "Python",
        "java": "Java",
        "javascript": "JavaScript",
        "golang": "Golang",
        "php": "PHP",
        "ruby": "Ruby",
        "rust": "Rust",
        "devops": "DevOps",
        "data": "Data",
        "ml": "ML",
        "ai": "ML",
    }

    def __init__(self) -> None:
        self.session_context: BrowserSessionContext | None = None

    def attach(self, session_context: BrowserSessionContext | None) -> None:
        self.session_context = session_context

    def discover(self, query: str, limit: int) -> list[JobCandidate]:
        with self._page_session() as page:
            results = self._discover_jobs_ch(page, query, limit)
            results.extend(self._discover_swissdevjobs(page, query, limit - len(results)))
            if len(results) < limit:
                results.extend(self._discover_generic_search(page, query, limit - len(results)))
            return self._dedupe(results, limit)

    def verify_job_posting(self, url: str) -> dict:
        with self._page_session() as page:
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_load_state("networkidle")
            screenshot = screenshot_path(self.adapter_name, "verify")
            page.screenshot(path=str(screenshot), full_page=True)
            body_text = page.locator("body").inner_text()[:1000]
            return {
                "adapter": self.adapter_name,
                "url": page.url,
                "title": page.title(),
                "status": "verified",
                "summary": body_text,
                "screenshot_path": str(screenshot),
            }

    def probe_application_flow(self, url: str) -> dict:
        with self._page_session() as page:
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_load_state("networkidle")
            apply_locator = (
                page.locator("a, button").filter(has_text=re.compile("apply", re.I)).first
            )
            clicked = False
            try:
                if apply_locator.is_visible():
                    apply_locator.click()
                    clicked = True
                    page.wait_for_load_state("networkidle")
            except Exception:
                clicked = False
            filled = safe_fill_dummy_fields(page)
            screenshot = screenshot_path(self.adapter_name, "probe")
            page.screenshot(path=str(screenshot), full_page=True)
            return {
                "adapter": self.adapter_name,
                "url": page.url,
                "title": page.title(),
                "apply_clicked": clicked,
                "dummy_fields_filled": filled,
                "stop_reason": "final_submit_boundary",
                "screenshot_path": str(screenshot),
            }

    @contextmanager
    def _page_session(self):
        session = resolve_session_context(self.session_context)
        with sync_playwright() as playwright:
            browser: Browser | None = None
            context: BrowserContext | None = None

            if session.cdp_url:
                browser = playwright.chromium.connect_over_cdp(
                    session.cdp_url,
                    slow_mo=session.slow_mo_ms,
                )
                context = browser.contexts[0] if browser.contexts else browser.new_context()
            elif session.user_data_dir:
                context = playwright.chromium.launch_persistent_context(
                    user_data_dir=path_or_none(session.user_data_dir) or ".pw-user-data",
                    executable_path=path_or_none(session.executable_path),
                    headless=not session.headed,
                    slow_mo=session.slow_mo_ms,
                    args=launch_arguments(),
                    no_viewport=True,
                )
            else:
                browser = playwright.chromium.launch(
                    executable_path=path_or_none(session.executable_path),
                    headless=not session.headed,
                    slow_mo=session.slow_mo_ms,
                    args=launch_arguments(),
                )
                context = browser.new_context(no_viewport=True)

            page = context.pages[0] if context.pages else context.new_page()
            try:
                yield page
            finally:
                context.close()
                if browser is not None:
                    browser.close()

    def _discover_jobs_ch(self, page, query: str, limit: int) -> list[JobCandidate]:
        if limit <= 0:
            return []
        url = f"https://www.jobs.ch/en/vacancies/?term={quote_plus(query)}"
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle")
        links = page.locator("a[href*='/en/vacancies/detail/'], a[href*='/job/']")
        return self._extract_site_results(
            page=page,
            links=links,
            source_page=url,
            limit=limit,
            company_name="Jobs.ch",
        )

    def _discover_swissdevjobs(self, page, query: str, limit: int) -> list[JobCandidate]:
        if limit <= 0:
            return []
        url = self._build_swissdevjobs_url(query)
        if url is None:
            return []
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle")
        links = page.locator("a[href*='/jobs/']")
        return self._extract_site_results(
            page=page,
            links=links,
            source_page=url,
            limit=limit,
            company_name="SwissDevJobs",
            disallow_substrings=("/jobs/Python/all", "/jobs/Java/all", "/jobs/JavaScript/all"),
        )

    def _discover_generic_search(self, page, query: str, limit: int) -> list[JobCandidate]:
        if limit <= 0:
            return []
        page.goto(build_search_url(query), wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle")
        return extract_job_candidates_from_page(page, self.adapter_name, limit)

    def _extract_site_results(
        self,
        *,
        page,
        links,
        source_page: str,
        limit: int,
        company_name: str,
        disallow_substrings: tuple[str, ...] = (),
    ) -> list[JobCandidate]:
        results: list[JobCandidate] = []
        seen_urls: set[str] = set()
        count = min(links.count(), max(limit * 6, limit))

        for index in range(count):
            link = links.nth(index)
            href = link.get_attribute("href") or ""
            text = link.inner_text().strip()
            resolved_href = urljoin(source_page, href)
            if not resolved_href.startswith("http"):
                continue
            if resolved_href in seen_urls:
                continue
            if any(fragment in resolved_href for fragment in disallow_substrings):
                continue
            if len(text) < 8:
                continue
            seen_urls.add(resolved_href)
            resolved_company_name = (
                company_name_from_url(resolved_href) if company_name == "" else company_name
            )
            results.append(
                JobCandidate(
                    source=self.adapter_name,
                    canonical_url=resolved_href,
                    title=text,
                    company_name=resolved_company_name,
                    summary=None,
                    evidence={"adapter": self.adapter_name, "source_page": source_page},
                )
            )
            if len(results) >= limit:
                return results

        return results

    def _build_swissdevjobs_url(self, query: str) -> str | None:
        lowered = query.lower()
        for keyword, slug in self.swissdevjobs_technology_map.items():
            if keyword in lowered:
                return f"https://swissdevjobs.ch/jobs/{slug}/all"
        return None

    def _dedupe(self, jobs: list[JobCandidate], limit: int) -> list[JobCandidate]:
        deduped: dict[str, JobCandidate] = {}
        for job in jobs:
            deduped[str(job.canonical_url)] = job
        return list(deduped.values())[:limit]
