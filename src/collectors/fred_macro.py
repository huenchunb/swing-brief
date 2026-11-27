"""FRED (Federal Reserve Economic Data) macro collector."""

import logging
from typing import Optional

import httpx

from src.schemas import MacroIndicator, MacroSnapshot

logger = logging.getLogger(__name__)

FRED_OBSERVATIONS_URL = "https://api.stlouisfed.org/fred/series/observations"

SERIES_CONFIG = {
    "fed_funds_rate": ("FEDFUNDS", "Effective Federal Funds Rate (%)"),
    "cpi": ("CPIAUCSL", "Consumer Price Index (All Urban Consumers)"),
    "m2_liquidity": ("M2SL", "M2 Money Stock (Billions USD)"),
}


def _na_indicator(series_id: str, label: str, error: str, status: str = "error") -> MacroIndicator:
    return MacroIndicator(
        series_id=series_id,
        label=label,
        latest_value="N/A",
        latest_date="N/A",
        previous_value="N/A",
        change_pct="N/A",
        yoy_change_pct="N/A",
        status=status,  # type: ignore[arg-type]
        error=error,
    )


def _fetch_single_series(
    http: httpx.Client,
    api_key: str,
    series_id: str,
    label: str,
) -> MacroIndicator:
    try:
        resp = http.get(
            FRED_OBSERVATIONS_URL,
            params={
                "series_id": series_id,
                "api_key": api_key,
                "file_type": "json",
                "sort_order": "desc",
                "limit": 15,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        observations = [
            obs for obs in payload.get("observations", [])
            if obs.get("value") not in (None, "", ".")
        ]
        if not observations:
            return _na_indicator(series_id, label, "No valid FRED observations returned")

        latest_val = float(observations[0]["value"])
        latest_date = str(observations[0]["date"])
        prev_val = float(observations[1]["value"]) if len(observations) > 1 else None

        change_pct: float | str = "N/A"
        if prev_val is not None and prev_val != 0:
            change_pct = round(((latest_val - prev_val) / prev_val) * 100.0, 4)

        yoy_change_pct: float | str = "N/A"
        if len(observations) >= 13:
            val_12m_ago = float(observations[12]["value"])
            if val_12m_ago != 0:
                yoy_change_pct = round(((latest_val - val_12m_ago) / val_12m_ago) * 100.0, 4)

        return MacroIndicator(
            series_id=series_id,
            label=label,
            latest_value=round(latest_val, 4),
            latest_date=latest_date,
            previous_value=round(prev_val, 4) if prev_val is not None else "N/A",
            change_pct=change_pct,
            yoy_change_pct=yoy_change_pct,
            status="ok",
        )
    except Exception as exc:
        logger.error("FRED collector failed for %s: %s", series_id, exc)
        return _na_indicator(series_id, label, str(exc))


def fetch_macro_snapshot(
    api_key: Optional[str],
    timeout: float = 15.0,
    client: Optional[httpx.Client] = None,
) -> MacroSnapshot:
    """Fetch FEDFUNDS, CPI, and M2 from FRED with graceful degradation."""
    if not api_key:
        msg = "FRED_API_KEY not configured"
        logger.warning(msg)
        return MacroSnapshot(
            status="error",
            fed_funds_rate=_na_indicator(*SERIES_CONFIG["fed_funds_rate"], msg, status="unavailable"),
            cpi=_na_indicator(*SERIES_CONFIG["cpi"], msg, status="unavailable"),
            m2_liquidity=_na_indicator(*SERIES_CONFIG["m2_liquidity"], msg, status="unavailable"),
            error=msg,
        )

    own_client = client is None
    http = client or httpx.Client(timeout=timeout)
    try:
        fed = _fetch_single_series(http, api_key, *SERIES_CONFIG["fed_funds_rate"])
        cpi = _fetch_single_series(http, api_key, *SERIES_CONFIG["cpi"])
        m2 = _fetch_single_series(http, api_key, *SERIES_CONFIG["m2_liquidity"])

        statuses = [fed.status, cpi.status, m2.status]
        if all(s == "ok" for s in statuses):
            overall = "ok"
        elif any(s == "ok" for s in statuses):
            overall = "partial"
        else:
            overall = "error"

        return MacroSnapshot(
            status=overall,  # type: ignore[arg-type]
            fed_funds_rate=fed,
            cpi=cpi,
            m2_liquidity=m2,
        )
    finally:
        if own_client:
            http.close()
