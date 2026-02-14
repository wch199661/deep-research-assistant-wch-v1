import os
from functools import lru_cache

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except Exception:  # pragma: no cover - fallback for restricted envs
    from pydantic import BaseModel

    class BaseSettings(BaseModel):
        def __init__(self, **data):
            env_data = {}
            for key in self.model_fields:
                env_key = key.upper()
                if env_key in os.environ:
                    env_data[key] = os.environ[env_key]
            env_data.update(data)
            super().__init__(**env_data)

    def SettingsConfigDict(**kwargs):  # type: ignore
        return kwargs


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Deep Research Academic Assistant"
    log_level: str = "INFO"

    cache_db_path: str = "./cache.db"
    sqlite_busy_timeout_ms: int = 5000
    cache_max_retries: int = 3
    cache_retry_base_delay_seconds: float = 0.1

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    enable_llm: bool = False

    fast_mode_max_sources: int = 5
    deep_mode_max_sources: int = 8
    full_mode_max_sources: int = 12

    fast_mode_context_chars: int = 6000
    deep_mode_context_chars: int = 12000
    full_mode_context_chars: int = 18000

    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    request_limit_per_minute: int = 60

    @property
    def allowed_origins_list(self) -> list[str]:
        origins = [item.strip() for item in self.allowed_origins.split(",") if item.strip()]
        return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
