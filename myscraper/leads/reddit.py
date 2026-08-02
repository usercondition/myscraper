"""Fetch Reddit search results via OAuth (preferred) or public JSON."""

from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import urlencode

import httpx

from myscraper.fetcher import Fetcher
from myscraper.leads.config import LeadScoutConfig
from myscraper.leads.reddit_auth import (
    RedditAuthError,
    RedditCredentials,
    fetch_app_token,
)

logger = logging.getLogger(__name__)

PUBLIC_SEARCH = "https://www.reddit.com/r/{subs}/search.json"
OAUTH_SEARCH = "https://oauth.reddit.com/r/{subs}/search"


def _post_from_child(child: dict[str, Any]) -> dict[str, Any] | None:
    data = child.get("data") or {}
    if data.get("stickied"):
        return None
    permalink = data.get("permalink") or ""
    url = f"https://www.reddit.com{permalink}" if permalink.startswith("/") else permalink
    return {
        "id": data.get("id"),
        "title": data.get("title") or "",
        "body": data.get("selftext") or "",
        "subreddit": data.get("subreddit") or "",
        "author": data.get("author") or "",
        "url": url,
        "created_utc": data.get("created_utc"),
        "ups": data.get("ups"),
        "num_comments": data.get("num_comments"),
        "link_flair_text": data.get("link_flair_text"),
    }


def _merge_posts(
    by_id: dict[str, dict[str, Any]],
    children: list[dict[str, Any]],
    query: str,
) -> None:
    for child in children:
        post = _post_from_child(child)
        if not post or not post.get("id"):
            continue
        existing = by_id.get(post["id"])
        if existing is None:
            post["matched_queries"] = [query]
            by_id[post["id"]] = post
        elif query not in existing["matched_queries"]:
            existing["matched_queries"].append(query)


def _search_with_fetcher(
    *,
    base_url: str,
    config: LeadScoutConfig,
    fetcher: Fetcher,
) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    for query in config.queries:
        params = {
            "q": query,
            "restrict_sr": "1",
            "sort": config.sort,
            "t": config.time_filter,
            "limit": min(100, max(1, config.limit_per_query)),
            "raw_json": 1,
        }
        url = f"{base_url}?{urlencode(params)}"
        logger.info("Reddit search: %s", query)
        try:
            response = fetcher.get(url)
            payload = response.json()
        except httpx.HTTPError as exc:
            logger.error("Reddit request failed for %r: %s", query, exc)
            continue
        except ValueError as exc:
            logger.error("Reddit JSON decode failed for %r: %s", query, exc)
            continue
        children = (payload.get("data") or {}).get("children") or []
        _merge_posts(by_id, children, query)
    return list(by_id.values())


def search_reddit(
    config: LeadScoutConfig,
    *,
    fetcher: Fetcher | None = None,
) -> list[dict[str, Any]]:
    """
    Search configured subreddits for each query.

    Prefers official OAuth (`REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET`).
    Falls back to public `.json` only when credentials are absent and the
    network still allows it (many datacenter IPs get HTTP 403).
    """
    subs = "+".join(config.subreddits)

    # Injected fetcher (tests / advanced use) talks to whatever base URL caller expects.
    if fetcher is not None:
        base = PUBLIC_SEARCH.format(subs=subs)
        return _search_with_fetcher(base_url=base, config=config, fetcher=fetcher)

    force_public = os.environ.get("REDDIT_FORCE_PUBLIC", "").strip() in {"1", "true", "yes"}
    if not force_public:
        try:
            creds = RedditCredentials.from_env(config.user_agent)
            token = fetch_app_token(creds, timeout=config.timeout_seconds)
            oauth_fetcher = Fetcher(
                user_agent=creds.user_agent,
                delay_seconds=config.delay_seconds,
                timeout_seconds=config.timeout_seconds,
                respect_robots=False,
                client=httpx.Client(
                    headers={
                        "User-Agent": creds.user_agent,
                        "Authorization": f"Bearer {token}",
                    },
                    timeout=config.timeout_seconds,
                    follow_redirects=True,
                ),
            )
            try:
                base = OAUTH_SEARCH.format(subs=subs)
                return _search_with_fetcher(
                    base_url=base, config=config, fetcher=oauth_fetcher
                )
            finally:
                oauth_fetcher.close()
        except RedditAuthError as exc:
            logger.warning("%s", exc)
            logger.warning("Falling back to public Reddit JSON (often blocked).")

    public_fetcher = Fetcher(
        user_agent=config.user_agent,
        delay_seconds=config.delay_seconds,
        timeout_seconds=config.timeout_seconds,
        respect_robots=False,
    )
    try:
        base = PUBLIC_SEARCH.format(subs=subs)
        return _search_with_fetcher(
            base_url=base, config=config, fetcher=public_fetcher
        )
    finally:
        public_fetcher.close()
