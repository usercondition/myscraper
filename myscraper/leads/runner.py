"""Orchestrate lead scouting, scoring, and export."""

from __future__ import annotations

import logging
from typing import Any

from myscraper.exporter import export_results
from myscraper.fetcher import Fetcher
from myscraper.leads.config import LeadScoutConfig
from myscraper.leads.reddit import search_reddit
from myscraper.leads.scoring import score_lead

logger = logging.getLogger(__name__)


def run_lead_scout(
    config: LeadScoutConfig,
    *,
    fetcher: Fetcher | None = None,
) -> list[dict[str, Any]]:
    posts = search_reddit(config, fetcher=fetcher)
    leads: list[dict[str, Any]] = []

    for post in posts:
        scored = score_lead(post["title"], post.get("body") or "", config)
        if scored.score < config.min_score:
            continue
        leads.append(
            {
                "score": round(scored.score, 2),
                "title": post["title"],
                "subreddit": post["subreddit"],
                "author": post["author"],
                "url": post["url"],
                "snippet": (post.get("body") or "")[:280],
                "created_utc": post.get("created_utc"),
                "ups": post.get("ups"),
                "num_comments": post.get("num_comments"),
                "flair": post.get("link_flair_text"),
                "matched_queries": post.get("matched_queries", []),
                "matched_include": scored.matched_include,
                "matched_intent": scored.matched_intent,
                "reasons": scored.reasons,
                "source": "reddit",
                "niche": config.name,
            }
        )

    leads.sort(key=lambda item: (-item["score"], -(item.get("created_utc") or 0)))
    leads = leads[: config.max_results]

    path = export_results(leads, config.output)
    logger.info("Kept %d lead(s) from %d post(s) -> %s", len(leads), len(posts), path)
    return leads
