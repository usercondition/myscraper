import os

import pytest

from myscraper.leads.reddit_auth import RedditAuthError, RedditCredentials


def test_credentials_require_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.delenv("REDDIT_CLIENT_SECRET", raising=False)
    with pytest.raises(RedditAuthError):
        RedditCredentials.from_env("ua")


def test_credentials_from_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("REDDIT_CLIENT_ID", "abc")
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "secret")
    monkeypatch.setenv("REDDIT_USER_AGENT", "custom-ua")
    creds = RedditCredentials.from_env("fallback")
    assert creds.client_id == "abc"
    assert creds.client_secret == "secret"
    assert creds.user_agent == "custom-ua"
    assert os.environ["REDDIT_CLIENT_ID"] == "abc"
