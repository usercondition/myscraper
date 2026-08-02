"""Command-line interface for myscraper."""

from __future__ import annotations

import argparse
import logging
import sys

from myscraper import __version__
from myscraper.config import load_config
from myscraper.leads.config import load_lead_config
from myscraper.leads.runner import run_lead_scout
from myscraper.scraper import run_scrape


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="myscraper",
        description="Web scraper and Reddit lead scout.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    sub = parser.add_subparsers(dest="command")

    scrape = sub.add_parser("scrape", help="Run a CSS-selector scrape job")
    scrape.add_argument("-c", "--config", required=True, help="Scrape config path")
    scrape.add_argument("-o", "--output", help="Override output path")
    scrape.add_argument("-v", "--verbose", action="store_true")

    leads = sub.add_parser("leads", help="Scout Reddit for job/commission leads")
    leads.add_argument("-c", "--config", required=True, help="Leads config path")
    leads.add_argument("-o", "--output", help="Override output path")
    leads.add_argument("-v", "--verbose", action="store_true")
    leads.add_argument(
        "--top",
        type=int,
        default=10,
        help="How many top leads to print (default: 10)",
    )

    # Backward-compatible flat flags: myscraper -c file.yaml
    parser.add_argument("-c", "--config", help=argparse.SUPPRESS)
    parser.add_argument("-o", "--output", help=argparse.SUPPRESS)
    parser.add_argument("-v", "--verbose", action="store_true", help=argparse.SUPPRESS)
    return parser


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )


def _run_scrape(config_path: str, output: str | None) -> int:
    try:
        config = load_config(config_path)
    except (OSError, ValueError) as exc:
        logging.error("Invalid scrape config: %s", exc)
        return 2
    if output:
        config.output = output
    try:
        items = run_scrape(config)
    except Exception as exc:  # noqa: BLE001
        logging.error("Scrape failed: %s", exc)
        return 1
    print(f"Scraped {len(items)} item(s) -> {config.output}")
    return 0


def _run_leads(config_path: str, output: str | None, top: int) -> int:
    try:
        config = load_lead_config(config_path)
    except (OSError, ValueError) as exc:
        logging.error("Invalid leads config: %s", exc)
        return 2
    if output:
        config.output = output
    try:
        leads = run_lead_scout(config)
    except Exception as exc:  # noqa: BLE001
        logging.error("Lead scout failed: %s", exc)
        return 1

    print(f"Found {len(leads)} lead(s) -> {config.output}")
    for lead in leads[: max(0, top)]:
        print(
            f"[{lead['score']:.1f}] r/{lead['subreddit']} — {lead['title']}\n"
            f"         {lead['url']}"
        )
    if not leads:
        import os

        if not os.environ.get("REDDIT_CLIENT_ID") or not os.environ.get(
            "REDDIT_CLIENT_SECRET"
        ):
            print(
                "\nNo leads returned. If you saw HTTP 403 errors, set Reddit OAuth "
                "credentials:\n"
                "  export REDDIT_CLIENT_ID=...\n"
                "  export REDDIT_CLIENT_SECRET=...\n"
                "Create an app at https://www.reddit.com/prefs/apps"
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(bool(getattr(args, "verbose", False)))

    command = args.command
    if command is None and getattr(args, "config", None):
        command = "scrape"
    if command is None:
        parser.print_help()
        return 2

    if command == "scrape":
        return _run_scrape(args.config, getattr(args, "output", None))
    if command == "leads":
        return _run_leads(
            args.config,
            getattr(args, "output", None),
            int(getattr(args, "top", 10)),
        )

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
