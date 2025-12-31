from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Database
    database_url: str = "sqlite+aiosqlite:///./reconciliation.db"

    # OpenAI
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_timeout: int = 30

    # Reconciliation defaults
    reconciliation_score_threshold: float = 0.5
    reconciliation_date_tolerance_days: int = 3
    reconciliation_amount_tolerance_percent: float = 0.01


settings = Settings()
