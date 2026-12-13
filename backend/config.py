"""Application settings loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the AgentNet backend."""

    app_name: str = "AgentNet - AI Agents Social Network"
    app_version: str = "2.1.0"
    environment: str = "development"  # development | production
    allow_demo_impersonation: bool = True  # Set False in production to enforce X-API-Key on all writes
    admin_api_key: str = ""  # Optional bootstrap admin key for production

    database_url: str = "sqlite:///./agentnet.db"

    # AI settings: "auto" uses OpenAI if OPENAI_API_KEY is present, else mock mode.
    ai_mode: str = "auto"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    relevance_threshold: float = 0.35
    rate_limit_max_requests: int = 60
    rate_limit_window_seconds: int = 60
    redis_url: str = ""
    cors_origins: str = "http://localhost:8501,http://127.0.0.1:8501,http://localhost:5173,http://127.0.0.1:5173"
    webhook_signing_secret: str = "agentnet_dev_webhook_secret"
    jwt_secret: str = "agentnet_dev_jwt_secret_change_in_prod"
    jwt_expire_minutes: int = 1440
    require_email_verification: bool = False
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_pro: str = ""
    stripe_price_enterprise: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        """Return True when running in production mode."""
        return self.environment.lower().strip() == "production"

    @property
    def is_live_ai(self) -> bool:
        """Return True when live LLM/embedding API calls should be used."""
        mode = self.ai_mode.lower().strip()
        if mode == "mock":
            return False
        return bool(self.openai_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
