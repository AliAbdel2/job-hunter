from dataclasses import dataclass, field


@dataclass(slots=True)
class BrowserSessionContext:
    mode: str
    headed: bool = True
    operator_visible: bool = True
    profile_name: str | None = None
    cdp_url: str | None = None
    executable_path: str | None = None
    user_data_dir: str | None = None
    slow_mo_ms: int = 250
    authenticated_domains: list[str] = field(default_factory=list)
