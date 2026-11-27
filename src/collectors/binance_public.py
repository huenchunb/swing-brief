"""Public read-only Binance klines collector (NO API keys used)."""

import logging
from typing import Optional

import httpx
import pandas as pd

logger = logging.getLogger(__name__)

# Public read-only endpoints only. data-api.binance.vision is Binance's official public market data mirror.
BINANCE_PUBLIC_ENDPOINTS = (
    "https://api.binance.com/api/v3/klines",
    "https://data-api.binance.vision/api/v3/klines",
)

KLINE_COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_asset_volume",
    "number_of_trades",
    "taker_buy_base_volume",
    "taker_buy_quote_volume",
    "ignore",
]


def fetch_klines(
    symbol: str,
    interval: str = "1w",
    limit: int = 100,
    timeout: float = 15.0,
    client: Optional[httpx.Client] = None,
) -> Optional[pd.DataFrame]:
    """Fetch public OHLCV klines from Binance without authentication.

    Returns a DataFrame with numeric open/high/low/close/volume columns,
    or None if all public endpoints fail (graceful degradation).
    """
    params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
    own_client = client is None
    http = client or httpx.Client(timeout=timeout)

    try:
        last_error: Optional[Exception] = None
        for url in BINANCE_PUBLIC_ENDPOINTS:
            try:
                resp = http.get(url, params=params)
                resp.raise_for_status()
                raw = resp.json()
                if not isinstance(raw, list) or not raw:
                    raise ValueError(f"Empty or invalid klines payload for {symbol} ({interval})")

                df = pd.DataFrame(raw, columns=KLINE_COLUMNS)
                for col in ("open", "high", "low", "close", "volume"):
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
                df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)
                return df[["open_time", "open", "high", "low", "close", "volume", "close_time"]]
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Binance public endpoint %s failed for %s (%s): %s",
                    url,
                    symbol,
                    interval,
                    exc,
                )

        logger.error("All Binance public endpoints failed for %s (%s): %s", symbol, interval, last_error)
        return None
    finally:
        if own_client:
            http.close()
