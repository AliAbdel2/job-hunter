from __future__ import annotations

from pathlib import Path

from app.core.config import get_settings
from app.domain.entities.browser import BrowserSessionContext


def resolve_session_context(
    explicit: BrowserSessionContext | None,
) -> BrowserSessionContext:
    if explicit is not None:
        return explicit

    settings = get_settings()
    mode = "cdp" if settings.chrome_cdp_url else "persistent"
    return BrowserSessionContext(
        mode=mode,
        headed=settings.browser_headed,
        operator_visible=True,
        profile_name=settings.chrome_profile_directory,
        cdp_url=settings.chrome_cdp_url,
        executable_path=settings.chrome_executable_path,
        user_data_dir=settings.chrome_user_data_dir,
        slow_mo_ms=settings.browser_slow_mo_ms,
    )


def launch_arguments() -> list[str]:
    return ["--start-maximized"]


def path_or_none(value: str | None) -> Path | None:
    return Path(value).expanduser() if value else None
