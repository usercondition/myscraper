"""Scrape orchestration: crawl pages, extract items, export results."""

from __future__ import annotations

import logging
from collections import deque
from typing import Any

from myscraper.config import ScrapeConfig
from myscraper.exporter import export_results
from myscraper.fetcher import Fetcher, RobotsDenied, iter_unique
from myscraper.parser import extract_items, extract_links

logger = logging.getLogger(__name__)


def run_scrape(config: ScrapeConfig, *, fetcher: Fetcher | None = None) -> list[dict[str, Any]]:
    """
    Execute a scrape job.

    Returns the collected items. Also writes them to config.output when
    at least one item is collected (or the file path is still created empty).
    """
    owns_fetcher = fetcher is None
    client = fetcher or Fetcher(
        user_agent=config.user_agent,
        delay_seconds=config.delay_seconds,
        timeout_seconds=config.timeout_seconds,
        respect_robots=config.respect_robots,
    )

    items: list[dict[str, Any]] = []
    queue: deque[str] = deque(iter_unique(config.start_urls))
    visited: set[str] = set()
    pages_fetched = 0

    try:
        while queue and pages_fetched < config.max_pages:
            url = queue.popleft()
            if url in visited:
                continue
            visited.add(url)

            try:
                html = client.get_text(url)
            except RobotsDenied as exc:
                logger.warning("%s", exc)
                continue
            except Exception as exc:  # noqa: BLE001 — keep crawl going
                logger.error("Failed to fetch %s: %s", url, exc)
                continue

            pages_fetched += 1
            logger.info("Fetched [%d/%d] %s", pages_fetched, config.max_pages, url)

            page_items = extract_items(
                html,
                page_url=url,
                item_selector=config.item_selector,
                fields=config.fields,
            )
            for item in page_items:
                item["_source_url"] = url
            items.extend(page_items)

            if config.follow_links and pages_fetched < config.max_pages:
                for link in extract_links(html, config.follow_links, page_url=url):
                    if link not in visited:
                        queue.append(link)
    finally:
        if owns_fetcher:
            client.close()

    output_path = export_results(items, config.output)
    logger.info("Wrote %d item(s) to %s", len(items), output_path)
    return items
