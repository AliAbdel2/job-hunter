from app.tools.browser.playwright import PlaywrightDiscoveryService


def test_build_swissdevjobs_url_for_python_query() -> None:
    service = PlaywrightDiscoveryService()
    assert (
        service._build_swissdevjobs_url("python engineer switzerland")
        == "https://swissdevjobs.ch/jobs/Python/all"
    )


def test_build_swissdevjobs_url_returns_none_for_unknown_query() -> None:
    service = PlaywrightDiscoveryService()
    assert service._build_swissdevjobs_url("product manager switzerland") is None
