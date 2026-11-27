"""Unit tests for Layer 1 collectors and graceful degradation."""

from datetime import datetime, timedelta, timezone

import httpx
import respx

from src.collectors.binance_public import BINANCE_PUBLIC_ENDPOINTS, fetch_klines
from src.collectors.etf_flows import FARSIDE_URLS, fetch_etf_flows
from src.collectors.fred_macro import FRED_OBSERVATIONS_URL, fetch_macro_snapshot
from src.collectors.token_unlocks import DEFILLAMA_EMISSION_URL, fetch_token_unlocks


@respx.mock
def test_binance_public_timeout_degrades_to_none():
    for url in BINANCE_PUBLIC_ENDPOINTS:
        respx.get(url).mock(side_effect=httpx.TimeoutException("timeout"))

    df = fetch_klines("BTCUSDT", interval="1w", limit=10)
    assert df is None


@respx.mock
def test_binance_public_fallback_to_vision_mirror():
    sample_kline = [
        [1700000000000, "36000", "37000", "35500", "36500", "1000", 1700604799999, "0", 10, "0", "0", "0"]
    ]
    respx.get(BINANCE_PUBLIC_ENDPOINTS[0]).mock(return_value=httpx.Response(451))
    respx.get(BINANCE_PUBLIC_ENDPOINTS[1]).mock(return_value=httpx.Response(200, json=sample_kline))

    df = fetch_klines("BTCUSDT", interval="1w", limit=1)
    assert df is not None
    assert len(df) == 1
    assert float(df["close"].iloc[0]) == 36500.0


@respx.mock
def test_fred_macro_missing_api_key_degrades():
    snap = fetch_macro_snapshot(api_key=None)
    assert snap.status == "error"
    assert snap.fed_funds_rate.latest_value == "N/A"
    assert snap.cpi.latest_value == "N/A"
    assert snap.m2_liquidity.latest_value == "N/A"


@respx.mock
def test_fred_macro_http_error_degrades():
    respx.get(FRED_OBSERVATIONS_URL).mock(return_value=httpx.Response(500))
    snap = fetch_macro_snapshot(api_key="dummy_key")
    assert snap.status == "error"
    assert snap.fed_funds_rate.latest_value == "N/A"
    assert snap.fed_funds_rate.status == "error"


@respx.mock
def test_etf_flows_broken_html_degrades_gracefully():
    respx.get(FARSIDE_URLS["BTC"]).mock(return_value=httpx.Response(200, text="<html><body>No table</body></html>"))
    respx.get(FARSIDE_URLS["ETH"]).mock(side_effect=httpx.ConnectError("blocked"))

    snap = fetch_etf_flows()
    assert snap.status == "error"
    assert snap.btc.status == "error"
    assert snap.btc.latest_net_flow_usd_m == "N/A"
    assert snap.eth.status == "error"
    assert snap.eth.latest_net_flow_usd_m == "N/A"


@respx.mock
def test_etf_flows_parses_valid_farside_table():
    html = """
    <html><body>
      <table>
        <tr><th>Date</th><th>IBIT</th><th>Total</th></tr>
        <tr><td>10 Nov 2026</td><td>100.0</td><td>150.5</td></tr>
        <tr><td>11 Nov 2026</td><td>(20.0)</td><td>(45.5)</td></tr>
      </table>
    </body></html>
    """
    respx.get(FARSIDE_URLS["BTC"]).mock(return_value=httpx.Response(200, text=html))
    respx.get(FARSIDE_URLS["ETH"]).mock(return_value=httpx.Response(503))

    snap = fetch_etf_flows()
    assert snap.status == "partial"
    assert snap.btc.status == "ok"
    assert snap.btc.latest_date == "11 Nov 2026"
    assert snap.btc.latest_net_flow_usd_m == -45.5
    assert snap.btc.last_5d_net_flow_usd_m == 105.0
    assert snap.eth.status == "error"


@respx.mock
def test_token_unlocks_filters_30_to_60_days_and_degrades_on_error():
    now = datetime(2026, 11, 26, tzinfo=timezone.utc)
    ts_in_window = int((now + timedelta(days=45)).timestamp())
    ts_too_soon = int((now + timedelta(days=10)).timestamp())
    ts_too_far = int((now + timedelta(days=90)).timestamp())

    respx.get(DEFILLAMA_EMISSION_URL.format(slug="sui")).mock(
        return_value=httpx.Response(
            200,
            json={
                "metadata": {
                    "events": [
                        {"timestamp": ts_too_soon, "noOfTokens": [1000], "description": "Too soon"},
                        {"timestamp": ts_in_window, "noOfTokens": [5000000], "description": "Core cliff"},
                        {"timestamp": ts_too_far, "noOfTokens": [9000], "description": "Too far"},
                    ]
                }
            },
        )
    )

    ok_snap = fetch_token_unlocks("sui", now_utc=now)
    assert ok_snap.status == "ok"
    assert ok_snap.events_count == 1
    assert ok_snap.events[0].days_until == 45
    assert ok_snap.events[0].tokens_amount == 5000000.0

    respx.get(DEFILLAMA_EMISSION_URL.format(slug="near")).mock(side_effect=httpx.TimeoutException("timeout"))
    err_snap = fetch_token_unlocks("near", now_utc=now)
    assert err_snap.status == "error"
    assert err_snap.events_count == 0
