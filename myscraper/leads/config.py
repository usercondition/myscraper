"""Configuration for Reddit lead scouting."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class LeadScoutConfig:
    """Search Reddit for commission / job-style leads in a niche."""

    name: str
    subreddits: list[str]
    queries: list[str]
    include_keywords: list[str] = field(default_factory=list)
    exclude_keywords: list[str] = field(default_factory=list)
    intent_phrases: list[str] = field(default_factory=list)
    time_filter: str = "week"  # hour, day, week, month, year, all
    sort: str = "new"
    limit_per_query: int = 25
    max_results: int = 50
    min_score: float = 1.0
    delay_seconds: float = 1.5
    user_agent: str = (
        "myscraper-leads/0.1 by u/local "
        "(+https://github.com/usercondition/myscraper; personal lead scout)"
    )
    timeout_seconds: float = 20.0
    output: str = "output/leads.json"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LeadScoutConfig:
        subreddits = []
        for raw in data.get("subreddits", []):
            name = str(raw).strip()
            if name.startswith("r/"):
                name = name[2:]
            subreddits.append(name)
        queries = list(data.get("queries", []))
        if not subreddits:
            raise ValueError("leads config needs at least one subreddit")
        if not queries:
            raise ValueError("leads config needs at least one query")

        return cls(
            name=str(data.get("name", "leads")),
            subreddits=subreddits,
            queries=queries,
            include_keywords=[k.lower() for k in data.get("include_keywords", [])],
            exclude_keywords=[k.lower() for k in data.get("exclude_keywords", [])],
            intent_phrases=[p.lower() for p in data.get("intent_phrases", [])],
            time_filter=str(data.get("time_filter", "week")),
            sort=str(data.get("sort", "new")),
            limit_per_query=int(data.get("limit_per_query", 25)),
            max_results=int(data.get("max_results", 50)),
            min_score=float(data.get("min_score", 1.0)),
            delay_seconds=float(data.get("delay_seconds", 1.5)),
            user_agent=str(
                data.get(
                    "user_agent",
                    "myscraper-leads/0.1 by u/local "
                    "(+https://github.com/usercondition/myscraper; personal lead scout)",
                )
            ),
            timeout_seconds=float(data.get("timeout_seconds", 20.0)),
            output=str(data.get("output", "output/leads.json")),
        )


def load_lead_config(path: str | Path) -> LeadScoutConfig:
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"config not found: {config_path}")

    text = config_path.read_text(encoding="utf-8")
    if config_path.suffix.lower() == ".json":
        import json

        data = json.loads(text)
    else:
        data = yaml.safe_load(text)

    if not isinstance(data, dict):
        raise ValueError("config root must be a mapping")
    return LeadScoutConfig.from_dict(data)
