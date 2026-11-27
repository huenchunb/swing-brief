"""Telegram Bot API Markdown delivery module."""

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"
MAX_MESSAGE_LENGTH = 4000


def _split_message(text: str, max_len: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Split long Markdown reports into Telegram-safe chunks on newline boundaries."""
    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    remaining = text
    while len(remaining) > max_len:
        split_at = remaining.rfind("\n", 0, max_len)
        if split_at <= 0:
            split_at = max_len
        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip("\n")
    if remaining:
        chunks.append(remaining)
    return chunks


def send_telegram_markdown(
    bot_token: Optional[str],
    chat_id: Optional[str],
    markdown_text: str,
    timeout: float = 15.0,
    client: Optional[httpx.Client] = None,
) -> bool:
    """Send a Markdown report to a private Telegram chat.

    Returns True if all chunks were delivered successfully, False otherwise.
    """
    if not bot_token or not chat_id:
        logger.error("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be configured in .env")
        return False

    url = f"{TELEGRAM_API_BASE}/bot{bot_token}/sendMessage"
    chunks = _split_message(markdown_text)

    own_client = client is None
    http = client or httpx.Client(timeout=timeout)
    try:
        for idx, chunk in enumerate(chunks, start=1):
            payload = {
                "chat_id": chat_id,
                "text": chunk,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True,
            }
            resp = http.post(url, json=payload)
            if resp.status_code == 400:
                # Fallback to plain text if Markdown syntax in LLM output triggers Telegram 400
                logger.warning(
                    "Telegram rejected Markdown on chunk %d/%d; retrying as plain text",
                    idx,
                    len(chunks),
                )
                payload.pop("parse_mode", None)
                resp = http.post(url, json=payload)

            resp.raise_for_status()
            body = resp.json()
            if not body.get("ok"):
                logger.error("Telegram API returned ok=false on chunk %d: %s", idx, body)
                return False
        return True
    except Exception as exc:
        logger.error("Failed to deliver report via Telegram: %s", exc)
        return False
    finally:
        if own_client:
            http.close()
