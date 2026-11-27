"""End-to-end pipeline and Layer 4 Telegram delivery tests."""

import httpx
import respx

from src.analytics.consolidator import build_swing_brief
from src.collectors.binance_public import BINANCE_PUBLIC_ENDPOINTS
from src.collectors.etf_flows import FARSIDE_URLS
from src.collectors.fred_macro import FRED_OBSERVATIONS_URL
from src.collectors.token_unlocks import DEFILLAMA_EMISSION_URL
from src.config import Settings, WatchlistAsset
from src.delivery.telegram_bot import _split_message, send_telegram_markdown
from src.synthesizer.payload import build_automation_payload


@respx.mock
def test_pipeline_survives_partial_collector_failures():
    # Binance succeeds with 60 candles, while FRED, ETFs, and DefiLlama all fail
    klines = [
        [1700000000000 + i * 86400000, str(100 + i), str(102 + i), str(98 + i), str(101 + i), "500", 0, "0", 1, "0", "0", "0"]
        for i in range(60)
    ]
    respx.get(BINANCE_PUBLIC_ENDPOINTS[0]).mock(return_value=httpx.Response(200, json=klines))
    respx.get(FRED_OBSERVATIONS_URL).mock(side_effect=httpx.TimeoutException("fred down"))
    respx.get(FARSIDE_URLS["BTC"]).mock(return_value=httpx.Response(503))
    respx.get(FARSIDE_URLS["ETH"]).mock(return_value=httpx.Response(503))
    respx.get(DEFILLAMA_EMISSION_URL.format(slug="solana")).mock(return_value=httpx.Response(500))

    settings = Settings(
        FRED_API_KEY="fake_key",
        TELEGRAM_BOT_TOKEN=None,
        TELEGRAM_CHAT_ID=None,
        TIMEZONE="America/Santiago",
    )
    watchlist = [WatchlistAsset(symbol="SOLUSDT", name="Solana", defillama_slug="solana")]

    brief = build_swing_brief(settings=settings, watchlist=watchlist)
    payload = build_automation_payload(brief)

    assert payload.data.timezone == "America/Santiago"
    assert payload.data.source_health.binance_public == "ok"
    assert payload.data.source_health.fred_macro == "error"
    assert payload.data.source_health.etf_flows == "error"
    assert payload.data.source_health.token_unlocks == "error"
    assert set(payload.data.source_health.degraded_sources) == {
        "fred_macro",
        "etf_flows",
        "token_unlocks",
    }
    assert payload.data.assets[0].technical.status == "ok"
    assert payload.data.assets[0].unlocks.status == "error"
    assert "strict_constraints" in payload.analysis_rules


@respx.mock
def test_telegram_delivery_success_and_chunking():
    chunks = _split_message("line\n" * 1000, max_len=100)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)

    respx.post("https://api.telegram.org/botTEST_TOKEN/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    ok = send_telegram_markdown(
        bot_token="TEST_TOKEN",
        chat_id="123456",
        markdown_text="# Weekly Swing Brief\n- BTCUSDT: Favorable",
    )
    assert ok is True
