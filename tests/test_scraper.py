from pathlib import Path

import httpx

from myscraper.config import FieldSpec, ScrapeConfig
from myscraper.fetcher import Fetcher
from myscraper.scraper import run_scrape

PAGE_1 = """
<html><body>
  <div class="item"><h2>Alpha</h2><a href="/a">link</a></div>
  <div class="item"><h2>Beta</h2><a href="/b">link</a></div>
  <a class="next" href="/page/2">next</a>
</body></html>
"""

PAGE_2 = """
<html><body>
  <div class="item"><h2>Gamma</h2><a href="/c">link</a></div>
</body></html>
"""


def test_run_scrape_with_mock_transport(tmp_path: Path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if request.url.path in {"/", ""}:
            return httpx.Response(200, text=PAGE_1)
        if request.url.path == "/page/2":
            return httpx.Response(200, text=PAGE_2)
        return httpx.Response(404, text="missing")

    transport = httpx.MockTransport(handler)
    client = httpx.Client(
        transport=transport,
        base_url="https://example.com",
        headers={"User-Agent": "myscraper-test"},
    )
    fetcher = Fetcher(
        user_agent="myscraper-test",
        delay_seconds=0,
        respect_robots=True,
        client=client,
    )

    config = ScrapeConfig(
        name="mock",
        start_urls=["https://example.com/"],
        item_selector="div.item",
        fields=[
            FieldSpec(name="title", selector="h2"),
            FieldSpec(name="href", selector="a", attr="href", absolute_url=True),
        ],
        follow_links="a.next",
        max_pages=2,
        delay_seconds=0,
        respect_robots=True,
        output=str(tmp_path / "results.json"),
    )

    items = run_scrape(config, fetcher=fetcher)
    assert [i["title"] for i in items] == ["Alpha", "Beta", "Gamma"]
    assert items[0]["href"] == "https://example.com/a"
    assert items[0]["_source_url"] == "https://example.com/"
    assert Path(config.output).is_file()
