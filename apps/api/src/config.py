from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator
from pathlib import Path


class Settings(BaseSettings):
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    supabase_url: str
    supabase_secret_key: str
    horizon_api_token: str = ""
    # Optional shared login for the dashboard. It has no account data.
    dashboard_user: str = "horizon"
    dashboard_password: str = ""
    # Who to ask for deletion of personal data. Beta requests are closed without it.
    support_email: str = Field(default="", pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    # Seconds read-only feed/portfolio responses are shared between requests;
    # 0 disables. Kept well below the 60 s dashboard polling interval.
    api_cache_seconds: float = Field(default=10, ge=0, le=60)
    # How often workers repeat an unchanged heartbeat (shared setting).
    heartbeat_interval_seconds: int = Field(default=300, ge=30, le=3600)
    # Upper bound for one database (PostgREST) request.
    database_timeout_seconds: float = Field(default=10, ge=1, le=60)

    @model_validator(mode="after")
    def production_requires_token(self):
        if self.app_env == "production" and len(self.horizon_api_token) < 32:
            raise ValueError(
                "Production requires HORIZON_API_TOKEN of at least 32 characters"
            )
        if self.app_env == "production" and 0 < len(self.dashboard_password) < 16:
            raise ValueError("Production requires DASHBOARD_PASSWORD of at least 16 characters, or none")
        return self

    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[3] / ".env",
            Path(__file__).resolve().parents[1] / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


settings = Settings()  # type: ignore[call-arg]
