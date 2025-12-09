from typing import Optional
from pathlib import Path
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables or .env file
    """

    # Environment
    env: str = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8001

    # CORS
    cors_allow_origins: str = "*"  # Comma-separated list of origins

    # Database
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "orats_tradier_advisor"
    postgres_user: str = "advisor_user"
    postgres_password: str = "change_me_strong_password"
    database_url: Optional[str] = None  # If set, overrides the above

    # ORATS API (Optional for basic system startup - make these optional)
    orats_api_key: Optional[str] = Field(default=None, alias="ORATS_API_KEY")
    orats_base_url: str = "https://api.orats.io/datav2/live/"

    # Tradier API (Optional for basic system startup)
    tradier_api_key: Optional[str] = Field(default=None, alias="TRADIER_API_KEY")
    tradier_base_url: str = "https://sandbox.tradier.com"
    tradier_env: str = "sandbox"  # Either 'sandbox' or 'live'

    # FRED API (Optional for basic system startup)
    fred_api_key: Optional[str] = Field(default=None, alias="FRED_API_KEY")
    fred_base_url: str = "https://api.stlouisfed.org"

    # LLM Provider (Optional for basic system startup)
    llm_provider: str = "deepseek"
    llm_api_key: Optional[str] = Field(default=None, alias="LLM_API_KEY")
    news_sentiment_model: str = "deepseek-reasoner"
    exit_decision_model: str = "deepseek-reasoner"
    explanation_model: str = "deepseek-reasoner"

    # DeepSeek specific (Optional for basic system startup)
    deepseek_api_key: Optional[str] = Field(default=None, alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = "https://api.deepseek.com"

    # Google/Gemini specific (Optional)
    google_ai_api_key: Optional[str] = Field(default=None, alias="GOOGLE_AI_API_KEY")
    google_ai_base_url: str = "https://generativelanguage.googleapis.com"

    # News API (Optional for basic system startup)
    news_api_key: Optional[str] = Field(default=None, alias="NEWS_API_KEY")  # Optional API key for news
    news_api_base_url: str = "https://newsapi.org"

    # Scheduler settings
    scan_interval_minutes: int = 15  # 15 minutes during market hours
    sentiment_refresh_minutes: int = 60  # 60 minutes during market hours
    macro_refresh_time: str = "07:30"  # HH:MM in 24h format, local server time
    market_open_time: str = "09:30"  # HH:MM in 24h format
    market_close_time: str = "16:00"  # HH:MM in 24h format
    market_timezone: str = "US/Eastern"

    # Trading defaults
    min_conviction: float = 70.0  # Default minimum conviction threshold
    max_new_trades_per_day: int = 3
    max_positions_per_symbol: int = 2
    max_leveraged_spread_positions: int = 2

    # DTE ranges for strategies
    dte_long_min: int = 30
    dte_long_max: int = 60
    dte_spread_min: int = 30
    dte_spread_max: int = 100

    # POP thresholds
    min_pop_normal_spread: float = 0.60
    min_pop_leveraged_spread: float = 0.70

    # Logging
    log_level: str = "INFO"
    log_file_path: Optional[str] = None  # Path to log file, None for console only

    # Frontend settings
    frontend_host: str = "localhost"
    frontend_port: int = 3000
    default_theme: str = "dark"  # 'dark' or 'light'

    # Safety settings
    panic_mode_default: bool = False
    scan_enabled_default: bool = True

    class Config:
        # Load from .env file in the repo root (app/core/config.py -> backend/ -> repo root)
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"


    def validate_for_runtime(self):
        """
        Validate that required API keys are present for runtime operations.
        This method should be called when starting the application to ensure
        all required keys are available.
        """
        errors = []
        # Since we made the keys optional with None defaults, we need to check if they're None or empty
        if not self.orats_api_key:
            errors.append("ORATS_API_KEY is required for runtime operation")
        if not self.tradier_api_key:
            errors.append("TRADIER_API_KEY is required for runtime operation")
        if not self.fred_api_key:
            errors.append("FRED_API_KEY is required for runtime operation")
        if not self.llm_api_key:
            errors.append("LLM_API_KEY is required for runtime operation")
        if not self.news_api_key:
            errors.append("NEWS_API_KEY is required for runtime operation")

        if errors:
            raise ValueError(f"Missing required API keys for runtime: {'; '.join(errors)}")

        return True


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance"""
    return Settings()


# Global settings instance
settings = get_settings()
