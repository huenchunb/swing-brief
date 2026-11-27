"""Public BTC and ETH ETF net flows collector (Farside Investors)."""

import logging
import re
from typing import Literal, Optional

import httpx
from bs4 import BeautifulSoup

from src.schemas import EtfAssetFlow, EtfFlowsSnapshot

logger = logging.getLogger(__name__)

FARSIDE_URLS: dict[Literal["BTC", "ETH"], str] = {
    "BTC": "https://farside.co.uk/btc/",
    "ETH": "https://farside.co.uk/eth/",
}

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

DATE_PATTERN = re.compile(r"^\d{1,2}\s+[A-Za-z]{3}\s+\d{4}$")


def _parse_farside_number(raw: str) -> Optional[float]:
    cleaned = raw.strip().replace(",", "")
    if not cleaned or cleaned in {"-", "—", "N/A", "n/a"}:
        return None
    negative = cleaned.startswith("(") and cleaned.endswith(")")
    if negative:
        cleaned = cleaned[1:-1]
    try:
        val = float(cleaned)
        return -val if negative else val
    except ValueError:
        return None


def _parse_farside_html(html: str, asset: Literal["BTC", "ETH"]) -> EtfAssetFlow:
    soup = BeautifulSoup(html, "lxml")
    tables = soup.find_all("table")
    if not tables:
        raise ValueError(f"No HTML tables found on Farside {asset} page")

    daily_rows: list[tuple[str, float]] = []
    for table in tables:
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if len(cells) < 2:
                continue
            date_str = cells[0]
            if not DATE_PATTERN.match(date_str):
                continue
            total_val = _parse_farside_number(cells[-1])
            if total_val is not None:
                daily_rows.append((date_str, total_val))
        if daily_rows:
            break

    if not daily_rows:
        raise ValueError(f"No dated ETF flow rows parsed for {asset}")

    latest_date, latest_flow = daily_rows[-1]
    last_5d_sum = round(sum(val for _, val in daily_rows[-5:]), 2)

    return EtfAssetFlow(
        asset=asset,
        status="ok",
        latest_date=latest_date,
        latest_net_flow_usd_m=round(latest_flow, 2),
        last_5d_net_flow_usd_m=last_5d_sum,
    )


def _fetch_single_etf(
    http: httpx.Client,
    asset: Literal["BTC", "ETH"],
) -> EtfAssetFlow:
    url = FARSIDE_URLS[asset]
    try:
        resp = http.get(url, headers=DEFAULT_HEADERS, follow_redirects=True)
        resp.raise_for_status()
        return _parse_farside_html(resp.text, asset)
    except Exception as exc:
        logger.error("ETF flow collector failed for %s (%s): %s", asset, url, exc)
        return EtfAssetFlow(
            asset=asset,
            status="error",
            latest_date="N/A",
            latest_net_flow_usd_m="N/A",
            last_5d_net_flow_usd_m="N/A",
            error=str(exc),
        )


def fetch_etf_flows(
    timeout: float = 15.0,
    client: Optional[httpx.Client] = None,
) -> EtfFlowsSnapshot:
    """Fetch BTC and ETH ETF net flows with graceful degradation."""
    own_client = client is None
    http = client or httpx.Client(timeout=timeout)
    try:
        btc = _fetch_single_etf(http, "BTC")
        eth = _fetch_single_etf(http, "ETH")

        if btc.status == "ok" and eth.status == "ok":
            overall = "ok"
        elif btc.status == "ok" or eth.status == "ok":
            overall = "partial"
        else:
            overall = "error"

        return EtfFlowsSnapshot(status=overall, btc=btc, eth=eth)  # type: ignore[arg-type]
    finally:
        if own_client:
            http.close()
