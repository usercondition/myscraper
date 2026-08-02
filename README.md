# myscraper

Personal lead radar + small web scraper.

Right now the useful path is **Reddit lead scouting** for resin 3D printing and CAD / commission work. There is also a generic CSS-selector scraper for sites that allow it.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Lead scout (resin + CAD)

Reddit blocks anonymous JSON from many networks. Create a free app at
[reddit.com/prefs/apps](https://www.reddit.com/prefs/apps) (type **script**), then:

```bash
export REDDIT_CLIENT_ID="your_client_id"
export REDDIT_CLIENT_SECRET="your_client_secret"
# optional override:
# export REDDIT_USER_AGENT="myscraper-leads/0.1 by u/YOURNAME"

myscraper leads -c examples/resin_cad_leads.yaml
python3 -m myscraper leads -c examples/resin_cad_leads.yaml --top 15
```

This searches configured subreddits for hire/commission-style posts, scores them for niche + buying intent, filters show-and-tell noise, and writes `output/resin_cad_leads.json`.

### Why this niche fits

| You offer | Where demand shows up |
| --- | --- |
| Resin printing | `r/3Dprintmything`, `r/resinprinting`, miniature / figurine commissions |
| CAD / modeling | `r/cad`, `r/Fusion360`, prototype / enclosure / replacement-part requests |
| Both | Custom parts, functional prints, “need an STL”, paid commissions |

Marketplaces (Facebook Marketplace, etc.) are usually a poor first target: login walls, anti-bot systems, and ToS friction. Reddit’s public search JSON is a better v1.

### Tune your niche

Edit `examples/resin_cad_leads.yaml`:

- `subreddits` — communities to search
- `queries` — Reddit search strings
- `include_keywords` — resin/CAD relevance boosts
- `intent_phrases` — hire / pay language
- `exclude_keywords` — drop “my first print”, “for sale”, giveaways
- `min_score` — raise to get fewer, sharper leads

## Generic scraper

```bash
myscraper scrape -c examples/quotes.yaml
# backward compatible:
myscraper -c examples/quotes.yaml
```

See `examples/quotes.yaml` for the CSS-selector config format.

## CLI

```text
myscraper leads  -c CONFIG [-o OUTPUT] [--top N] [-v]
myscraper scrape -c CONFIG [-o OUTPUT] [-v]
```

## Tests

```bash
pytest
```

## Notes

- Use a descriptive User-Agent and keep `delay_seconds` polite.
- Prefer official APIs when you outgrow public Reddit JSON (OAuth app).
- Only collect public posts you intend to reply to manually; don’t spam.
- JavaScript-heavy marketplaces need a different approach than this tool.
