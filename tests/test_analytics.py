"""Unit tests for Layer 2 pure-Python quantitative analytics."""

import pandas as pd

from src.analytics.indicators import compute_technical_metrics


def _make_ohlcv(n: int = 60, start_price: float = 100.0, step: float = 1.0) -> pd.DataFrame:
    rows = []
    for i in range(n):
        close = start_price + i * step
        rows.append(
            {
                "open": close - 0.5,
                "high": close + 2.0,
                "low": close - 2.0,
                "close": close,
                "volume": 1000.0,
            }
        )
    return pd.DataFrame(rows)


def test_compute_technical_metrics_bullish_uptrend():
    weekly_df = _make_ohlcv(n=60, start_price=100.0, step=2.0)
    daily_df = _make_ohlcv(n=60, start_price=160.0, step=1.0)

    metrics = compute_technical_metrics(weekly_df=weekly_df, daily_df=daily_df)
    assert metrics.status == "ok"
    assert metrics.weekly_trend == "bullish"
    assert isinstance(metrics.weekly_ema_20, float)
    assert isinstance(metrics.weekly_ema_50, float)
    assert metrics.weekly_ema_20 > metrics.weekly_ema_50
    assert isinstance(metrics.weekly_rsi_14, float)
    assert isinstance(metrics.daily_atr_14, float)
    assert isinstance(metrics.distance_to_support_pct, float)
    assert isinstance(metrics.distance_to_resistance_pct, float)


def test_compute_technical_metrics_missing_data_degrades():
    metrics = compute_technical_metrics(weekly_df=None, daily_df=None)
    assert metrics.status == "error"
    assert metrics.weekly_ema_20 == "N/A"
    assert metrics.weekly_rsi_14 == "N/A"
    assert metrics.daily_atr_14 == "N/A"
