from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="Job Hunter", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=True, alias="APP_DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    database_url: str = Field(
        default="sqlite+pysqlite:///./data/job_hunter.db",
        alias="DATABASE_URL",
    )
    data_dir: Path = Field(default=Path("./data"), alias="DATA_DIR")
    exa_api_key: str | None = Field(default=None, alias="EXA_API_KEY")
    langsmith_api_key: str | None = Field(default=None, alias="LANGSMITH_API_KEY")
    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    browser_headed: bool = Field(default=True, alias="BROWSER_HEADED")
    browser_slow_mo_ms: int = Field(default=250, alias="BROWSER_SLOW_MO_MS")
    chrome_executable_path: str | None = Field(default=None, alias="CHROME_EXECUTABLE_PATH")
    chrome_user_data_dir: str | None = Field(default=None, alias="CHROME_USER_DATA_DIR")
    chrome_profile_directory: str | None = Field(default=None, alias="CHROME_PROFILE_DIRECTORY")
    chrome_cdp_url: str | None = Field(default=None, alias="CHROME_CDP_URL")
    chroma_collection_name: str = Field(
        default="user_profiles",
        alias="CHROMA_COLLECTION_NAME",
    )
    chroma_path: Path = Field(default=Path("./data/chroma"), alias="CHROMA_PATH")
    agent_llm_model: str = Field(
        default="google_gemini_2_5_flash",
        alias="AGENT_LLM_MODEL",
    )
    agent_use_vision: bool = Field(default=True, alias="AGENT_USE_VISION")
    agent_use_thinking: bool = Field(default=True, alias="AGENT_USE_THINKING")
    agent_max_steps: int = Field(default=25, alias="AGENT_MAX_STEPS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
