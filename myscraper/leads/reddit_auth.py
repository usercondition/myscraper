"""Reddit OAuth helpers (client-credentials for read-only search)."""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx


class RedditAuthError(RuntimeError):
    """Raised when Reddit credentials are missing or token exchange fails."""


@dataclass
class RedditCredentials:
    client_id: str
    client_secret: str
    user_agent: str

    @classmethod
    def from_env(cls, default_user_agent: str) -> RedditCredentials:
        client_id = os.environ.get("REDDIT_CLIENT_ID", "").strip()
        client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "").strip()
        user_agent = os.environ.get("REDDIT_USER_AGENT", default_user_agent).strip()
        if not client_id or not client_secret:
            raise RedditAuthError(
                "Reddit now blocks anonymous JSON from many networks. "
                "Set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET "
                "(create a 'script' or 'web app' at https://www.reddit.com/prefs/apps)."
            )
        return cls(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
        )


def fetch_app_token(creds: RedditCredentials, *, timeout: float = 20.0) -> str:
    """Exchange client id/secret for an application-only OAuth token."""
    with httpx.Client(timeout=timeout, headers={"User-Agent": creds.user_agent}) as client:
        response = client.post(
            "https://www.reddit.com/api/v1/access_token",
            data={"grant_type": "client_credentials"},
            auth=(creds.client_id, creds.client_secret),
        )
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RedditAuthError(f"Reddit token request failed: {exc}") from exc
        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise RedditAuthError(f"Reddit token response missing access_token: {payload}")
        return str(token)
