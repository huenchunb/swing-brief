"""Pure-Python deterministic technical indicators (EMA 20/50, ATR 14, RSI 14, S/R)."""

import logging
from typing import Optional

import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator
from ta.volatility import AverageTrueRange

from src.schemas import TechnicalMetrics

logger = logging.getLogger(__name__)


def _safe_float(val: object, decimals: int = 4) -> float | str:
    try:
        fval = float(val)  # type: ignore[arg-type]
        if pd.isna(fval):
            return "N/A"
        return round(fval, decimals)
    except (TypeError, ValueError):
        return "N/A"


def compute_technical_metrics(
    weekly_df: Optional[pd.DataFrame],
    daily_df: Optional[pd.DataFrame],
    sr_lookback_days: int = 30,
) -> TechnicalMetrics:
    """Compute deterministic swing-trading indicators from 1w and 1d OHLCV DataFrames.

    Never exposes raw price series. Returns TechnicalMetrics with 'N/A' fields on missing data.
    """
    if weekly_df is None or weekly_df.empty or daily_df is None or daily_df.empty:
        return TechnicalMetrics(
            status="error",
            error="Missing weekly or daily OHLCV data from Binance public endpoint",
        )

    try:
        w_close = weekly_df["close"].astype(float)
        d_high = daily_df["high"].astype(float)
        d_low = daily_df["low"].astype(float)
        d_close = daily_df["close"].astype(float)

        last_close = float(d_close.iloc[-1])

        ema_20_val = (
            _safe_float(EMAIndicator(close=w_close, window=20).ema_indicator().iloc[-1])
            if len(w_close) >= 20
            else "N/A"
        )
        ema_50_val = (
            _safe_float(EMAIndicator(close=w_close, window=50).ema_indicator().iloc[-1])
            if len(w_close) >= 50
            else "N/A"
        )

        weekly_trend = "N/A"
        if isinstance(ema_20_val, float) and isinstance(ema_50_val, float):
            if last_close > ema_20_val > ema_50_val:
                weekly_trend = "bullish"
            elif last_close < ema_20_val < ema_50_val:
                weekly_trend = "bearish"
            else:
                weekly_trend = "neutral"

        price_vs_ema20_pct = (
            round(((last_close - ema_20_val) / ema_20_val) * 100.0, 2)
            if isinstance(ema_20_val, float) and ema_20_val != 0
            else "N/A"
        )
        price_vs_ema50_pct = (
            round(((last_close - ema_50_val) / ema_50_val) * 100.0, 2)
            if isinstance(ema_50_val, float) and ema_50_val != 0
            else "N/A"
        )

        weekly_rsi = (
            _safe_float(RSIIndicator(close=w_close, window=14).rsi().iloc[-1], decimals=2)
            if len(w_close) >= 15
            else "N/A"
        )

        atr_val = (
            _safe_float(
                AverageTrueRange(high=d_high, low=d_low, close=d_close, window=14)
                .average_true_range()
                .iloc[-1],
                decimals=4,
            )
            if len(d_close) >= 15
            else "N/A"
        )
        atr_pct = (
            round((atr_val / last_close) * 100.0, 2)
            if isinstance(atr_val, float) and last_close != 0
            else "N/A"
        )

        # Recent support & resistance from the last `sr_lookback_days` daily candles
        recent_slice = daily_df.tail(sr_lookback_days)
        recent_support = _safe_float(recent_slice["low"].min(), decimals=4)
        recent_resistance = _safe_float(recent_slice["high"].max(), decimals=4)

        dist_support_pct = (
            round(((last_close - recent_support) / last_close) * 100.0, 2)
            if isinstance(recent_support, float) and last_close != 0
            else "N/A"
        )
        dist_resistance_pct = (
            round(((recent_resistance - last_close) / last_close) * 100.0, 2)
            if isinstance(recent_resistance, float) and last_close != 0
            else "N/A"
        )

        return TechnicalMetrics(
            status="ok",
            last_close=round(last_close, 4),
            weekly_ema_20=ema_20_val,
            weekly_ema_50=ema_50_val,
            weekly_trend=weekly_trend,  # type: ignore[arg-type]
            price_vs_ema20_pct=price_vs_ema20_pct,
            price_vs_ema50_pct=price_vs_ema50_pct,
            weekly_rsi_14=weekly_rsi,
            daily_atr_14=atr_val,
            daily_atr_14_pct=atr_pct,
            recent_support=recent_support,
            recent_resistance=recent_resistance,
            distance_to_support_pct=dist_support_pct,
            distance_to_resistance_pct=dist_resistance_pct,
        )
    except Exception as exc:
        logger.error("Error computing technical metrics: %s", exc)
        return TechnicalMetrics(status="error", error=str(exc))
