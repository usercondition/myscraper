"""Load and validate scraper configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import yaml


@dataclass
class FieldSpec:
    """How to extract one field from a page or item."""

    name: str
    selector: str
    attr: str | None = None  # None => text content
    many: bool = False
    absolute_url: bool = False


@dataclass
class ScrapeConfig:
    """Top-level scrape job definition."""

    name: str
    start_urls: list[str]
    item_selector: str | None = None
    fields: list[FieldSpec] = field(default_factory=list)
    follow_links: str | None = None
    max_pages: int = 10
    delay_seconds: float = 1.0
    respect_robots: bool = True
    user_agent: str = "myscraper/0.1 (+https://github.com/usercondition/myscraper)"
    timeout_seconds: float = 20.0
    output: str = "output/results.json"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScrapeConfig:
        fields = [
            FieldSpec(
                name=f["name"],
                selector=f["selector"],
                attr=f.get("attr"),
                many=bool(f.get("many", False)),
                absolute_url=bool(f.get("absolute_url", False)),
            )
            for f in data.get("fields", [])
        ]
        if not data.get("start_urls"):
            raise ValueError("config must include at least one start_urls entry")
        if not fields:
            raise ValueError("config must include at least one field")

        return cls(
            name=str(data.get("name", "scrape")),
            start_urls=list(data["start_urls"]),
            item_selector=data.get("item_selector"),
            fields=fields,
            follow_links=data.get("follow_links"),
            max_pages=int(data.get("max_pages", 10)),
            delay_seconds=float(data.get("delay_seconds", 1.0)),
            respect_robots=bool(data.get("respect_robots", True)),
            user_agent=str(
                data.get(
                    "user_agent",
                    "myscraper/0.1 (+https://github.com/usercondition/myscraper)",
                )
            ),
            timeout_seconds=float(data.get("timeout_seconds", 20.0)),
            output=str(data.get("output", "output/results.json")),
        )


def load_config(path: str | Path) -> ScrapeConfig:
    """Load a YAML or JSON scrape config from disk."""
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"config not found: {config_path}")

    text = config_path.read_text(encoding="utf-8")
    if config_path.suffix.lower() in {".yaml", ".yml"}:
        data = yaml.safe_load(text)
    elif config_path.suffix.lower() == ".json":
        import json

        data = json.loads(text)
    else:
        # Prefer YAML for extensionless / unknown files.
        data = yaml.safe_load(text)

    if not isinstance(data, dict):
        raise ValueError("config root must be a mapping")
    return ScrapeConfig.from_dict(data)


def resolve_url(base: str, value: str) -> str:
    """Turn a possibly-relative URL into an absolute one."""
    return urljoin(base, value)
