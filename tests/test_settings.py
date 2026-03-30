from app.core.config import Settings


def test_settings_defaults() -> None:
    settings = Settings()
    assert settings.app_name == "Job Hunter"
    assert settings.database_url.startswith("sqlite+pysqlite:///")
    assert settings.browser_headed is True
    assert settings.agent_llm_model == "google_gemini_2_5_flash"
