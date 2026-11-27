"""Configuration loader for environment variables and watchlist.yaml."""

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WATCHLIST_PATH = PROJECT_ROOT / "config" / "watchlist.yaml"


class WatchlistAsset(BaseModel):
    """Single crypto asset entry from config/watchlist.yaml."""

    symbol: str = Field(..., description="Binance public spot symbol, e.g. BTCUSDT")
    name: str = Field(..., description="Human-readable asset name")
    defillama_slug: Optional[str] = Field(
        default=None,
        description="DefiLlama emissions protocol slug (None if not applicable)",
    )


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    fred_api_key: Optional[str] = Field(default=None, alias="FRED_API_KEY")
    telegram_bot_token: Optional[str] = Field(default=None, alias="TELEGRAM_BOT_TOKEN")
    telegram_chat_id: Optional[str] = Field(default=None, alias="TELEGRAM_CHAT_ID")
    timezone: str = Field(default="America/Santiago", alias="TIMEZONE")
    http_timeout_seconds: float = Field(default=15.0, alias="HTTP_TIMEOUT_SECONDS")


def load_settings() -> Settings:
    """Load settings from environment variables and .env file."""
    return Settings()


def load_watchlist(path: Path = DEFAULT_WATCHLIST_PATH) -> list[WatchlistAsset]:
    """Load and validate the watchlist YAML file."""
    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    assets = raw.get("assets", [])
    return [WatchlistAsset.model_validate(item) for item in assets]
