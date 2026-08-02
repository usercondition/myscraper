# myscraper

A small, configurable web scraper. Point it at a YAML (or JSON) config with CSS selectors and it fetches pages, extracts fields, optionally follows pagination links, and writes JSON / JSONL / CSV.

Built to be polite by default: configurable delay between requests and `robots.txt` respect.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Or with requirements:

```bash
pip install -r requirements.txt
pip install -e .
```

## Quick start

```bash
myscraper -c examples/quotes.yaml
# or
python -m myscraper -c examples/quotes.yaml -o output/quotes.csv
```

This scrapes [quotes.toscrape.com](https://quotes.toscrape.com/) (a public practice site) and writes results under `output/`.

## Config format

```yaml
name: my-job
start_urls:
  - https://example.com/list
item_selector: "article.card"   # optional; omit to scrape the whole page once
fields:
  - name: title
    selector: "h2"
  - name: url
    selector: "a"
    attr: href
    absolute_url: true
  - name: tags
    selector: ".tag"
    many: true
follow_links: "a.next"          # optional pagination / crawl selector
max_pages: 10
delay_seconds: 1.0
respect_robots: true
user_agent: "myscraper/0.1 (+https://github.com/usercondition/myscraper)"
timeout_seconds: 20
output: output/results.json     # .json | .jsonl | .csv
```

### Field options

| Key | Meaning |
| --- | --- |
| `name` | Output key |
| `selector` | CSS selector relative to the item (or page) |
| `attr` | HTML attribute to read (default: text content) |
| `many` | Collect all matches into a list |
| `absolute_url` | Resolve relative URLs against the page URL |

Each item also gets `_source_url` for the page it came from.

## CLI

```text
myscraper -c CONFIG [-o OUTPUT] [-v] [--version]
```

## Library usage

```python
from myscraper.config import load_config
from myscraper.scraper import run_scrape

items = run_scrape(load_config("examples/quotes.yaml"))
```

## Tests

```bash
pytest
```

## Notes

- Only scrape sites you have permission to access, and follow their terms.
- Keep `respect_robots: true` and a non-zero `delay_seconds` unless you have a good reason not to.
- For JavaScript-heavy sites this scraper is not enough — you would need a browser automation layer.
