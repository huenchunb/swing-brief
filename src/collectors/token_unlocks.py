"""Public token unlocks collector (DefiLlama emissions endpoint)."""

import logging
from datetime import datetime, timezone
from typing import Optional

import httpx

from src.schemas import AssetUnlockSnapshot, TokenUnlockEvent

logger = logging.getLogger(__name__)

DEFILLAMA_EMISSION_URL = "https://api.llama.fi/emission/{slug}"


def fetch_token_unlocks(
    slug: Optional[str],
    window_min_days: int = 30,
    window_max_days: int = 60,
    now_utc: Optional[datetime] = None,
    timeout: float = 15.0,
    client: Optional[httpx.Client] = None,
) -> AssetUnlockSnapshot:
    """Fetch upcoming token unlock events in [window_min_days, window_max_days].

    Degrades gracefully to status='error' on network/schema failures without raising.
    """
    if not slug:
        return AssetUnlockSnapshot(
            status="not_applicable",
            window_days_min=window_min_days,
            window_days_max=window_max_days,
        )

    reference_now = now_utc or datetime.now(timezone.utc)
    url = DEFILLAMA_EMISSION_URL.format(slug=slug)
    own_client = client is None
    http = client or httpx.Client(timeout=timeout)

    try:
        resp = http.get(url)
        if resp.status_code == 404:
            return AssetUnlockSnapshot(
                status="none_scheduled",
                window_days_min=window_min_days,
                window_days_max=window_max_days,
            )
        resp.raise_for_status()
        payload = resp.json()

        # DefiLlama may wrap body as a JSON string inside `body` or return direct dict
        if isinstance(payload, dict) and isinstance(payload.get("body"), str):
            import json
            payload = json.loads(payload["body"])

        raw_events = []
        if isinstance(payload, dict):
            metadata = payload.get("metadata") or {}
            raw_events = metadata.get("events") or payload.get("events") or []

        matched: list[TokenUnlockEvent] = []
        for ev in raw_events:
            ts = ev.get("timestamp")
            if ts is None:
                continue
            ev_dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
            days_until = int((ev_dt - reference_now).total_seconds() // 86400)
            if window_min_days <= days_until <= window_max_days:
                no_of_tokens = ev.get("noOfTokens")
                tokens_sum: float | str = "N/A"
                if isinstance(no_of_tokens, list) and no_of_tokens:
                    tokens_sum = round(sum(float(x) for x in no_of_tokens if x is not None), 2)
                elif isinstance(no_of_tokens, (int, float)):
                    tokens_sum = round(float(no_of_tokens), 2)

                matched.append(
                    TokenUnlockEvent(
                        date=ev_dt.strftime("%Y-%m-%d"),
                        days_until=days_until,
                        tokens_amount=tokens_sum,
                        usd_value="N/A",
                        pct_of_circulating="N/A",
                        description=str(ev.get("description") or ev.get("category") or "").strip(),
                    )
                )

        matched.sort(key=lambda item: item.days_until)
        return AssetUnlockSnapshot(
            status="ok" if matched else "none_scheduled",
            window_days_min=window_min_days,
            window_days_max=window_max_days,
            events_count=len(matched),
            events=matched,
        )
    except Exception as exc:
        logger.error("Token unlocks collector failed for slug '%s': %s", slug, exc)
        return AssetUnlockSnapshot(
            status="error",
            window_days_min=window_min_days,
            window_days_max=window_max_days,
            error=str(exc),
        )
    finally:
        if own_client:
            http.close()
