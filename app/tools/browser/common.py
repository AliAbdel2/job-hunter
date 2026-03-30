from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import quote_plus, urlparse

from app.core.config import get_settings
from app.domain.schemas.job import JobCandidate

SEARCH_INDICATORS = (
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
    "hiring",
    "apply",
)
PROFILE_INDICATORS = (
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
)
SEARCH_HOST_BLOCKLIST = (
    "google.com",
    "bing.com",
    "duckduckgo.com",
    "search.yahoo.com",
)


class BrowserPage(Protocol):
    @property
    def url(self) -> str: ...

    def title(self) -> str: ...

    def locator(self, selector: str): ...

    def wait_for_load_state(self, state: str = "load", timeout: float | None = None) -> None: ...


RESULT_SELECTORS = (
    "[data-testid='result-title-a']",
    "article a[href]",
    "a[href]",
)


def build_search_url(query: str) -> str:
    shaped = f"{query} jobs careers opening apply"
    return f"https://duckduckgo.com/?q={quote_plus(shaped)}"


def ensure_screenshot_dir() -> Path:
    settings = get_settings()
    path = settings.data_dir / "screenshots"
    path.mkdir(parents=True, exist_ok=True)
    return path


def screenshot_path(adapter_name: str, prefix: str) -> Path:
    timestamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return ensure_screenshot_dir() / f"{prefix}-{adapter_name}-{timestamp}.png"


def company_name_from_url(url: str) -> str:
    hostname = urlparse(url).hostname or "unknown-source"
    return hostname.removeprefix("www.").split(".")[0].replace("-", " ").title()


def is_likely_job_url(url: str, text: str) -> bool:
    lower_url = url.lower()
    lower_text = text.lower()
    haystack = f"{lower_url} {lower_text}"
    if any(host in lower_url for host in SEARCH_HOST_BLOCKLIST):
        return False
    if any(indicator in haystack for indicator in PROFILE_INDICATORS):
        return False
    return any(indicator in haystack for indicator in SEARCH_INDICATORS)


def extract_job_candidates_from_page(
    page: BrowserPage,
    source_name: str,
    limit: int,
) -> list[JobCandidate]:
    results: list[JobCandidate] = []
    seen_urls: set[str] = set()

    for selector in RESULT_SELECTORS:
        anchors = page.locator(selector)
        count = min(anchors.count(), max(limit * 6, limit))
        for index in range(count):
            anchor = anchors.nth(index)
            href = anchor.get_attribute("href") or ""
            text = anchor.inner_text().strip()
            if not href.startswith("http"):
                continue
            if href in seen_urls:
                continue
            if not is_likely_job_url(href, text):
                continue
            seen_urls.add(href)
            results.append(
                JobCandidate(
                    source=source_name,
                    canonical_url=href,
                    title=text or page.title(),
                    company_name=company_name_from_url(href),
                    summary=None,
                    evidence={"adapter": source_name, "source_page": page.url},
                )
            )
            if len(results) >= limit:
                return results

    return results


async def extract_job_candidates_from_async_page(
    page,
    source_name: str,
    limit: int,
) -> list[JobCandidate]:
    results: list[JobCandidate] = []
    seen_urls: set[str] = set()

    for selector in RESULT_SELECTORS:
        anchors = page.locator(selector)
        count = min(await anchors.count(), max(limit * 6, limit))
        for index in range(count):
            anchor = anchors.nth(index)
            href = await anchor.get_attribute("href") or ""
            text = (await anchor.inner_text()).strip()
            if not href.startswith("http"):
                continue
            if href in seen_urls:
                continue
            if not is_likely_job_url(href, text):
                continue
            seen_urls.add(href)
            results.append(
                JobCandidate(
                    source=source_name,
                    canonical_url=href,
                    title=text or await page.title(),
                    company_name=company_name_from_url(href),
                    summary=None,
                    evidence={"adapter": source_name, "source_page": page.url},
                )
            )
            if len(results) >= limit:
                return results

    return results


def safe_fill_dummy_fields(page: BrowserPage, max_fields: int = 3) -> int:
    selector = (
        "input:not([type=hidden]):not([type=submit]):not([type=button])"
        ":not([type=checkbox]):not([type=radio]):not([type=file])"
        ":not([type=password]), textarea"
    )
    text_inputs = page.locator(selector)
    filled = 0
    count = text_inputs.count()
    for index in range(count):
        if filled >= max_fields:
            break
        field = text_inputs.nth(index)
        if not field.is_visible():
            continue
        input_type = (field.get_attribute("type") or "text").lower()
        value = "test@example.com" if input_type == "email" else "Test placeholder"
        try:
            field.fill(value)
        except Exception:
            continue
        filled += 1
    return filled


async def safe_fill_dummy_fields_async(page, max_fields: int = 3) -> int:
    selector = (
        "input:not([type=hidden]):not([type=submit]):not([type=button])"
        ":not([type=checkbox]):not([type=radio]):not([type=file])"
        ":not([type=password]), textarea"
    )
    text_inputs = page.locator(selector)
    filled = 0
    count = await text_inputs.count()
    for index in range(count):
        if filled >= max_fields:
            break
        field = text_inputs.nth(index)
        if not await field.is_visible():
            continue
        input_type = ((await field.get_attribute("type")) or "text").lower()
        value = "test@example.com" if input_type == "email" else "Test placeholder"
        try:
            await field.fill(value)
        except Exception:
            continue
        filled += 1
    return filled
