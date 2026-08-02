"""Command-line interface for myscraper."""

from __future__ import annotations

import argparse
import logging
import sys

from myscraper import __version__
from myscraper.config import load_config
from myscraper.scraper import run_scrape


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="myscraper",
        description="Configurable, polite web scraper driven by a YAML/JSON config.",
    )
    parser.add_argument(
        "-c",
        "--config",
        required=True,
        help="Path to scrape config (YAML or JSON)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Override output path from config (.json, .jsonl, or .csv)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    try:
        config = load_config(args.config)
    except (OSError, ValueError) as exc:
        logging.error("Invalid config: %s", exc)
        return 2

    if args.output:
        config.output = args.output

    try:
        items = run_scrape(config)
    except Exception as exc:  # noqa: BLE001
        logging.error("Scrape failed: %s", exc)
        return 1

    print(f"Scraped {len(items)} item(s) -> {config.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
