"""Consolidates all 4 Layer 1 sources into a single Pydantic-validated SwingBriefData."""

from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

import httpx

from src.analytics.indicators import compute_technical_metrics
from src.collectors.binance_public import fetch_klines
from src.collectors.etf_flows import fetch_etf_flows
from src.collectors.fred_macro import fetch_macro_snapshot
from src.collectors.token_unlocks import fetch_token_unlocks
from src.config import Settings, WatchlistAsset
from src.schemas import AssetBrief, SourceHealth, SwingBriefData


def build_swing_brief(
    settings: Settings,
    watchlist: list[WatchlistAsset],
    client: Optional[httpx.Client] = None,
) -> SwingBriefData:
    """Run all collectors and analytics, returning a validated SwingBriefData object."""
    own_client = client is None
    http = client or httpx.Client(timeout=settings.http_timeout_seconds)

    try:
        tz = ZoneInfo(settings.timezone)
        generated_at = datetime.now(tz).isoformat(timespec="seconds")

        macro = fetch_macro_snapshot(
            api_key=settings.fred_api_key,
            timeout=settings.http_timeout_seconds,
            client=http,
        )
        etf_flows = fetch_etf_flows(
            timeout=settings.http_timeout_seconds,
            client=http,
        )

        asset_briefs: list[AssetBrief] = []
        tech_ok = 0
        unlock_errors = 0
        unlock_applicable = 0

        for item in watchlist:
            weekly_df = fetch_klines(
                symbol=item.symbol,
                interval="1w",
                limit=100,
                timeout=settings.http_timeout_seconds,
                client=http,
            )
            daily_df = fetch_klines(
                symbol=item.symbol,
                interval="1d",
                limit=100,
                timeout=settings.http_timeout_seconds,
                client=http,
            )
            technical = compute_technical_metrics(weekly_df=weekly_df, daily_df=daily_df)
            if technical.status == "ok":
                tech_ok += 1

            unlocks = fetch_token_unlocks(
                slug=item.defillama_slug,
                timeout=settings.http_timeout_seconds,
                client=http,
            )
            if item.defillama_slug:
                unlock_applicable += 1
                if unlocks.status == "error":
                    unlock_errors += 1

            asset_briefs.append(
                AssetBrief(
                    symbol=item.symbol,
                    name=item.name,
                    technical=technical,
                    unlocks=unlocks,
                )
            )

        if tech_ok == len(watchlist) and len(watchlist) > 0:
            binance_health = "ok"
        elif tech_ok > 0:
            binance_health = "partial"
        else:
            binance_health = "error"

        if unlock_applicable == 0 or unlock_errors == 0:
            unlocks_health = "ok"
        elif unlock_errors < unlock_applicable:
            unlocks_health = "partial"
        else:
            unlocks_health = "error"

        degraded: list[str] = []
        if binance_health != "ok":
            degraded.append("binance_public")
        if macro.status != "ok":
            degraded.append("fred_macro")
        if etf_flows.status != "ok":
            degraded.append("etf_flows")
        if unlocks_health != "ok":
            degraded.append("token_unlocks")

        source_health = SourceHealth(
            binance_public=binance_health,  # type: ignore[arg-type]
            fred_macro=macro.status,
            etf_flows=etf_flows.status,
            token_unlocks=unlocks_health,  # type: ignore[arg-type]
            degraded_sources=degraded,
        )

        return SwingBriefData(
            generated_at=generated_at,
            timezone=settings.timezone,
            source_health=source_health,
            macro=macro,
            etf_flows=etf_flows,
            assets=asset_briefs,
        )
    finally:
        if own_client:
            http.close()
