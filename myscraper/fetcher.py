"""HTTP fetching with rate limiting and robots.txt support."""

from __future__ import annotations

import time
import urllib.robotparser
from collections.abc import Iterator
from urllib.parse import urlparse

import httpx


class RobotsDenied(PermissionError):
    """Raised when robots.txt disallows a URL for this user-agent."""


class Fetcher:
    """Polite HTTP client: shared session, delay, optional robots checks."""

    def __init__(
        self,
        *,
        user_agent: str,
        delay_seconds: float = 1.0,
        timeout_seconds: float = 20.0,
        respect_robots: bool = True,
        client: httpx.Client | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.delay_seconds = max(0.0, delay_seconds)
        self.timeout_seconds = timeout_seconds
        self.respect_robots = respect_robots
        self._client = client or httpx.Client(
            headers={"User-Agent": user_agent},
            timeout=timeout_seconds,
            follow_redirects=True,
        )
        self._owns_client = client is None
        self._last_request_at = 0.0
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Fetcher:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _throttle(self) -> None:
        if self.delay_seconds <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        remaining = self.delay_seconds - elapsed
        if remaining > 0:
            time.sleep(remaining)

    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser | None:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in self._robots:
            return self._robots[origin]

        robots_url = f"{origin}/robots.txt"
        parser = urllib.robotparser.RobotFileParser()
        parser.set_url(robots_url)
        try:
            self._throttle()
            response = self._client.get(robots_url)
            self._last_request_at = time.monotonic()
            if response.status_code >= 400:
                self._robots[origin] = None
                return None
            parser.parse(response.text.splitlines())
            self._robots[origin] = parser
            return parser
        except httpx.HTTPError:
            self._robots[origin] = None
            return None

    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parser = self._robots_for(url)
        if parser is None:
            return True
        return parser.can_fetch(self.user_agent, url)

    def get(self, url: str) -> httpx.Response:
        if not self.allowed(url):
            raise RobotsDenied(f"robots.txt disallows fetching {url}")
        self._throttle()
        response = self._client.get(url)
        self._last_request_at = time.monotonic()
        response.raise_for_status()
        return response

    def get_text(self, url: str) -> str:
        return self.get(url).text


def iter_unique(urls: list[str]) -> Iterator[str]:
    seen: set[str] = set()
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        yield url
