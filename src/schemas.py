"""Pydantic v2 schemas defining the strict deterministic JSON contract."""

from typing import Literal, Optional, Union

from pydantic import BaseModel, Field

NAValue = Union[float, int, str, None]


class MacroIndicator(BaseModel):
    """Single macroeconomic series snapshot from FRED."""

    series_id: str
    label: str
    latest_value: Union[float, Literal["N/A"]] = "N/A"
    latest_date: Union[str, Literal["N/A"]] = "N/A"
    previous_value: Union[float, Literal["N/A"]] = "N/A"
    change_pct: Union[float, Literal["N/A"]] = "N/A"
    yoy_change_pct: Union[float, Literal["N/A"]] = "N/A"
    status: Literal["ok", "error", "unavailable"] = "ok"
    error: Optional[str] = None


class MacroSnapshot(BaseModel):
    """Consolidated macro data from FRED."""

    status: Literal["ok", "partial", "error"] = "ok"
    fed_funds_rate: MacroIndicator
    cpi: MacroIndicator
    m2_liquidity: MacroIndicator
    error: Optional[str] = None


class EtfAssetFlow(BaseModel):
    """Recent net ETF flow summary for BTC or ETH."""

    asset: Literal["BTC", "ETH"]
    status: Literal["ok", "error"] = "ok"
    latest_date: Union[str, Literal["N/A"]] = "N/A"
    latest_net_flow_usd_m: Union[float, Literal["N/A"]] = "N/A"
    last_5d_net_flow_usd_m: Union[float, Literal["N/A"]] = "N/A"
    source: str = "Farside Investors"
    error: Optional[str] = None


class EtfFlowsSnapshot(BaseModel):
    """Consolidated BTC and ETH ETF net flows."""

    status: Literal["ok", "partial", "error"] = "ok"
    btc: EtfAssetFlow
    eth: EtfAssetFlow


class TokenUnlockEvent(BaseModel):
    """Single upcoming token unlock event within the configured window."""

    date: str
    days_until: int
    tokens_amount: Union[float, Literal["N/A"]] = "N/A"
    usd_value: Union[float, Literal["N/A"]] = "N/A"
    pct_of_circulating: Union[float, Literal["N/A"]] = "N/A"
    description: str = ""


class AssetUnlockSnapshot(BaseModel):
    """Upcoming token unlocks (30-60d window) for a single asset."""

    status: Literal["ok", "none_scheduled", "not_applicable", "error"] = "not_applicable"
    window_days_min: int = 30
    window_days_max: int = 60
    events_count: int = 0
    events: list[TokenUnlockEvent] = Field(default_factory=list)
    error: Optional[str] = None


class TechnicalMetrics(BaseModel):
    """Deterministic technical indicators computed in pure Python (no raw candles)."""

    status: Literal["ok", "error"] = "ok"
    last_close: Union[float, Literal["N/A"]] = "N/A"
    weekly_ema_20: Union[float, Literal["N/A"]] = "N/A"
    weekly_ema_50: Union[float, Literal["N/A"]] = "N/A"
    weekly_trend: Literal["bullish", "bearish", "neutral", "N/A"] = "N/A"
    price_vs_ema20_pct: Union[float, Literal["N/A"]] = "N/A"
    price_vs_ema50_pct: Union[float, Literal["N/A"]] = "N/A"
    weekly_rsi_14: Union[float, Literal["N/A"]] = "N/A"
    daily_atr_14: Union[float, Literal["N/A"]] = "N/A"
    daily_atr_14_pct: Union[float, Literal["N/A"]] = "N/A"
    recent_support: Union[float, Literal["N/A"]] = "N/A"
    recent_resistance: Union[float, Literal["N/A"]] = "N/A"
    distance_to_support_pct: Union[float, Literal["N/A"]] = "N/A"
    distance_to_resistance_pct: Union[float, Literal["N/A"]] = "N/A"
    error: Optional[str] = None


class AssetBrief(BaseModel):
    """Consolidated per-asset quantitative + unlock snapshot."""

    symbol: str
    name: str
    technical: TechnicalMetrics
    unlocks: AssetUnlockSnapshot


class SourceHealth(BaseModel):
    """Tracks which upstream sources succeeded or degraded to N/A."""

    binance_public: Literal["ok", "partial", "error"]
    fred_macro: Literal["ok", "partial", "error"]
    etf_flows: Literal["ok", "partial", "error"]
    token_unlocks: Literal["ok", "partial", "error"]
    degraded_sources: list[str] = Field(default_factory=list)


class SwingBriefData(BaseModel):
    """Master validated data payload passed to Layer 3 (synthesizer)."""

    generated_at: str
    timezone: str
    source_health: SourceHealth
    macro: MacroSnapshot
    etf_flows: EtfFlowsSnapshot
    assets: list[AssetBrief]


class AutomationPayload(BaseModel):
    """Final Layer 3 output: deterministic data + strict LLM analysis rules."""

    analysis_rules: dict[str, object]
    data: SwingBriefData
