from __future__ import annotations

import asyncio
import re

from browser_use import BrowserSession

from app.domain.entities.browser import BrowserSessionContext
from app.domain.schemas.job import JobCandidate
from app.tools.browser.base import BrowserAdapter
from app.tools.browser.common import (
    build_search_url,
    extract_job_candidates_from_async_page,
    safe_fill_dummy_fields_async,
    screenshot_path,
)
from app.tools.browser.playwright import PlaywrightDiscoveryService
from app.tools.browser.session import launch_arguments, resolve_session_context


class BrowserUseDiscoveryService(BrowserAdapter):
    adapter_name = "browser_use"

    def __init__(self) -> None:
        self.session_context: BrowserSessionContext | None = None

    def attach(self, session_context: BrowserSessionContext | None) -> None:
        self.session_context = session_context

    def discover(self, query: str, limit: int) -> list[JobCandidate]:
        try:
            results = asyncio.run(self._discover_async(query, limit))
        except Exception:
            results = []
        if results:
            return results
        return self._fallback_discover_with_playwright(query, limit)

    def verify_job_posting(self, url: str) -> dict:
        return asyncio.run(self._verify_async(url))

    def probe_application_flow(self, url: str) -> dict:
        return asyncio.run(self._probe_async(url))

    def _new_session(self) -> BrowserSession:
        session_context = resolve_session_context(self.session_context)
        return BrowserSession(
            cdp_url=session_context.cdp_url,
            executable_path=session_context.executable_path,
            headless=not session_context.headed,
            args=launch_arguments(),
            user_data_dir=session_context.user_data_dir,
            profile_directory=session_context.profile_name,
            highlight_elements=True,
            wait_between_actions=max(session_context.slow_mo_ms / 1000, 0.1),
        )

    async def _discover_async(self, query: str, limit: int) -> list[JobCandidate]:
        session = self._new_session()
        try:
            await session.start()
            await session.navigate_to(build_search_url(query))
            page = await session.must_get_current_page()
            return await extract_job_candidates_from_async_page(page, self.adapter_name, limit)
        finally:
            await session.stop()

    def _fallback_discover_with_playwright(self, query: str, limit: int) -> list[JobCandidate]:
        fallback = PlaywrightDiscoveryService()
        fallback.attach(self.session_context)
        results = fallback.discover(query, limit)
        return [
            result.model_copy(
                update={
                    "source": self.adapter_name,
                    "evidence": {
                        **result.evidence,
                        "adapter": self.adapter_name,
                        "fallback_adapter": "playwright",
                    },
                }
            )
            for result in results
        ]

    async def _verify_async(self, url: str) -> dict:
        session = self._new_session()
        try:
            await session.start()
            await session.navigate_to(url)
            screenshot = screenshot_path(self.adapter_name, "verify")
            await session.take_screenshot(path=str(screenshot))
            return {
                "adapter": self.adapter_name,
                "url": await session.get_current_page_url(),
                "title": await session.get_current_page_title(),
                "status": "verified",
                "summary": (await session.get_state_as_text())[:1000],
                "screenshot_path": str(screenshot),
            }
        finally:
            await session.stop()

    async def _probe_async(self, url: str) -> dict:
        session = self._new_session()
        try:
            await session.start()
            await session.navigate_to(url)
            page = await session.must_get_current_page()
            apply_locator = (
                page.locator("a, button").filter(has_text=re.compile("apply", re.I)).first
            )
            clicked = False
            try:
                if await apply_locator.is_visible():
                    await apply_locator.click()
                    clicked = True
                    await page.wait_for_load_state("networkidle")
            except Exception:
                clicked = False
            filled = await safe_fill_dummy_fields_async(page)
            screenshot = screenshot_path(self.adapter_name, "probe")
            await session.take_screenshot(path=str(screenshot))
            return {
                "adapter": self.adapter_name,
                "url": await session.get_current_page_url(),
                "title": await session.get_current_page_title(),
                "apply_clicked": clicked,
                "dummy_fields_filled": filled,
                "stop_reason": "final_submit_boundary",
                "dummy_data_policy": "safe_non_destructive_only",
                "screenshot_path": str(screenshot),
            }
        finally:
            await session.stop()
