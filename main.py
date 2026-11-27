"""CLI entry point for Swing Brief (ready for weekly /automation execution).

Usage:
    python main.py --collect [--output report_data.json]
    python main.py --deliver --input report.md
    cat report.md | python main.py --deliver
"""

import argparse
import logging
import sys
from pathlib import Path

from src.analytics.consolidator import build_swing_brief
from src.config import DEFAULT_WATCHLIST_PATH, load_settings, load_watchlist
from src.delivery.telegram_bot import send_telegram_markdown
from src.synthesizer.payload import build_automation_payload


def _configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
    )


def _cmd_collect(watchlist_path: Path, output_path: Path | None) -> int:
    settings = load_settings()
    watchlist = load_watchlist(watchlist_path)
    brief_data = build_swing_brief(settings=settings, watchlist=watchlist)
    payload = build_automation_payload(brief_data)
    json_output = payload.model_dump_json(indent=2)

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json_output, encoding="utf-8")

    print(json_output)
    return 0


def _cmd_deliver(input_path: str | None) -> int:
    settings = load_settings()
    if input_path and input_path != "-":
        markdown_text = Path(input_path).read_text(encoding="utf-8")
    else:
        markdown_text = sys.stdin.read()

    if not markdown_text.strip():
        logging.getLogger(__name__).error("Empty Markdown content provided for delivery")
        return 1

    ok = send_telegram_markdown(
        bot_token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
        markdown_text=markdown_text,
        timeout=settings.http_timeout_seconds,
    )
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic weekly crypto Swing Trading pipeline for Antigravity /automation"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--collect",
        action="store_true",
        help="Run Layers 1-3 and output the validated JSON payload + analysis rules",
    )
    mode.add_argument(
        "--deliver",
        action="store_true",
        help="Run Layer 4 and send a Markdown report to Telegram",
    )
    parser.add_argument(
        "--watchlist",
        type=Path,
        default=DEFAULT_WATCHLIST_PATH,
        help="Path to watchlist YAML file (default: config/watchlist.yaml)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional file path to also save the collected JSON payload",
    )
    parser.add_argument(
        "--input",
        type=str,
        default=None,
        help="Markdown file path to deliver (or '-' / stdin)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging to stderr",
    )

    args = parser.parse_args()
    _configure_logging(verbose=args.verbose)

    if args.collect:
        return _cmd_collect(watchlist_path=args.watchlist, output_path=args.output)
    return _cmd_deliver(input_path=args.input)


if __name__ == "__main__":
    raise SystemExit(main())
