from pathlib import Path

import httpx

from myscraper.fetcher import Fetcher
from myscraper.leads.config import LeadScoutConfig, load_lead_config
from myscraper.leads.runner import run_lead_scout
from myscraper.leads.scoring import score_lead


def test_score_prefers_hire_intent():
    config = LeadScoutConfig(
        name="test",
        subreddits=["3Dprinting"],
        queries=["x"],
        include_keywords=["resin", "cad"],
        intent_phrases=["looking for", "willing to pay"],
        exclude_keywords=["for sale", "my first print"],
    )
    good = score_lead(
        "Looking for someone to resin print a miniature",
        "Willing to pay for a quality print.",
        config,
    )
    bad = score_lead("My first print", "Just finished this resin mini", config)
    assert good.score >= 1.5
    assert bad.score < 0


def test_load_resin_example_config():
    config = load_lead_config("examples/resin_cad_leads.yaml")
    assert "resinprinting" in config.subreddits
    assert config.min_score >= 1.0
    assert any("looking for" in q for q in config.queries)


def test_run_lead_scout_mock(tmp_path: Path):
    payload = {
        "data": {
            "children": [
                {
                    "data": {
                        "id": "abc123",
                        "title": "Looking for CAD help on a resin enclosure",
                        "selftext": "Need someone willing to pay for a Fusion 360 model.",
                        "subreddit": "3Dprinting",
                        "author": "poster1",
                        "permalink": "/r/3Dprinting/comments/abc123/looking/",
                        "created_utc": 1700000000,
                        "ups": 3,
                        "num_comments": 2,
                        "link_flair_text": "Help",
                        "stickied": False,
                    }
                },
                {
                    "data": {
                        "id": "zzz",
                        "title": "My first print",
                        "selftext": "showcase resin",
                        "subreddit": "resinprinting",
                        "author": "poster2",
                        "permalink": "/r/resinprinting/comments/zzz/first/",
                        "created_utc": 1700000001,
                        "ups": 10,
                        "num_comments": 1,
                        "stickied": False,
                    }
                },
            ]
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        headers={"User-Agent": "myscraper-test"},
    )
    fetcher = Fetcher(
        user_agent="myscraper-test",
        delay_seconds=0,
        respect_robots=False,
        client=client,
    )
    config = LeadScoutConfig(
        name="resin-cad",
        subreddits=["3Dprinting", "resinprinting"],
        queries=['"looking for" resin'],
        include_keywords=["resin", "cad", "fusion 360"],
        intent_phrases=["looking for", "willing to pay"],
        exclude_keywords=["my first print", "showcase"],
        delay_seconds=0,
        min_score=1.5,
        output=str(tmp_path / "leads.json"),
    )
    leads = run_lead_scout(config, fetcher=fetcher)
    assert len(leads) == 1
    assert leads[0]["title"].startswith("Looking for CAD")
    assert leads[0]["source"] == "reddit"
    assert Path(config.output).is_file()
