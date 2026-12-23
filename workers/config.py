from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    supabase_url: str
    supabase_secret_key: str

    alpaca_news_url: str = "wss://stream.data.alpaca.markets/v1beta1/news"
    alpaca_news_history_url: str = "https://data.alpaca.markets/v1beta1/news"
    alpaca_data_url: str = "https://data.alpaca.markets/v2"
    alpaca_paper_url: str = "https://paper-api.alpaca.markets/v2"
    alpaca_api_key_id: str
    alpaca_api_secret_key: str
    quant_engine_path: str | None = None
    quant_paths: int = Field(default=10000, ge=1000, le=100000)
    quant_horizon_days: int = Field(default=5, ge=1, le=30)
    paper_trading_enabled: bool = False
    max_order_notional: float = Field(default=100, gt=0, le=10000)
    max_equity_fraction: float = Field(default=0.01, gt=0, le=0.1)
    max_open_positions: int = Field(default=5, ge=1, le=20)
    min_signal_score: float = Field(default=60, ge=0, le=100)
    min_profit_probability: float = Field(default=0.60, ge=0.5, le=1)
    max_signal_age_seconds: int = Field(default=900, ge=1, le=3600)
    max_quote_age_seconds: int = Field(default=120, ge=1, le=300)
    min_share_price: float = Field(default=5, gt=0)
    stop_loss_fraction: float = Field(default=0.05, gt=0, lt=1)
    take_profit_fraction: float = Field(default=0.10, gt=0, le=10)
    max_holding_days: int = Field(default=5, ge=1, le=30)

    # Assumed fee per filled paper order, in USD. Unset means "not recorded".
    modeled_fee_per_order: float | None = Field(default=None, ge=0, le=100)

    # Recurring schedules, in seconds. Bounds keep a typo from hammering the
    # database or silently stopping a loop.
    database_timeout_seconds: float = Field(default=15, ge=1, le=120)
    recovery_interval_seconds: int = Field(default=300, ge=5, le=3600)
    # Used instead while the previous recovery cycle found due work.
    recovery_busy_interval_seconds: int = Field(default=30, ge=5, le=3600)
    trading_interval_seconds: int = Field(default=30, ge=5, le=300)
    # Unchanged worker status is rewritten at most this often per component.
    heartbeat_interval_seconds: int = Field(default=300, ge=30, le=3600)
    # Rows fetched per recovery query; a backlog drains over several cycles.
    recovery_batch_size: int = Field(default=20, ge=1, le=100)
    # News feed: how often to save progress and look for gaps to fill.
    news_feed_check_seconds: int = Field(default=60, ge=10, le=3600)
    # Backfill re-reads this much before each gap; duplicates are ignored.
    news_gap_overlap_seconds: int = Field(default=120, ge=0, le=3600)
    # Older missing time is recorded as unresolved instead of requested.
    news_gap_max_hours: int = Field(default=24, ge=1, le=168)
    news_gap_recovery_enabled: bool = True
    # How often to look for signals whose outcome can be measured.
    outcome_interval_seconds: int = Field(default=3600, ge=300, le=86400)
    outcome_tracking_enabled: bool = True
    # Email alerts. The only adapter writes messages to files in the outbox folder.
    alert_delivery_enabled: bool = False
    alert_interval_seconds: int = Field(default=30, ge=5, le=3600)
    alert_batch_size: int = Field(default=20, ge=1, le=100)
    alert_outbox_path: str = str(Path(__file__).resolve().parents[1] / ".alert-outbox")
    # Address of the website, for links in messages.
    public_base_url: str = Field(default="http://localhost:3000", pattern=r"^https?://[^\s]+$")
    # Workload controls for incidents: suspend nonessential work without
    # touching ingestion, snapshot/signal recovery or trading safety.
    feature_recovery_enabled: bool = True
    portfolio_capture_enabled: bool = True
    portfolio_history_enabled: bool = True
    # Upper bound for exponential backoff after transient database failures.
    failure_backoff_max_seconds: int = Field(default=600, ge=30, le=3600)
    # Minimum spacing between portfolio snapshots while the market is open.
    portfolio_open_interval_seconds: int = Field(default=300, ge=60, le=3600)
    # Spacing outside market hours, as reported by the broker clock.
    portfolio_closed_interval_seconds: int = Field(default=3600, ge=300, le=86400)
    # Daily broker performance history is refreshed at most this often.
    portfolio_history_refresh_seconds: int = Field(default=3600, ge=300, le=86400)
    # An unchanged account is still recorded at least this often.
    portfolio_unchanged_max_seconds: int = Field(default=21600, ge=300, le=86400)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


settings = Settings()  # type: ignore[call-arg]
