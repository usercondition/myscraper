# Ops Follow-up Audit

Read-only second set of eyes for HubSpot + orders. Flags exceptions only:

1. **Unanswered** — inbound email with no newer reply (default SLA: 24h)
2. **Quote overdue** — deal stage looks like quote/proposal and is idle (default: 48h)
3. **Paid idle** — paid/processing order with no movement (default: 24h)

Messaging (Discord/Telegram/Slack) is intentionally deferred. For now the agent prints a digest and exposes MCP tools Cursor can call.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# put your HubSpot Private App token in .env

cp config/ops_audit.example.yaml config/ops_audit.yaml   # if you want a local copy
cp data/orders.sample.json data/orders.json              # optional sample orders

# Offline check (orders only)
ops-audit --skip-hubspot

# Live HubSpot + orders
ops-audit

# JSON for piping / agents
ops-audit --json
```

## HubSpot setup (read-only)

1. HubSpot → **Settings → Integrations → Private Apps → Create**
2. Scopes (minimum):
   - `crm.objects.deals.read`
   - `crm.schemas.deals.read` (pipelines/stage labels)
3. Copy the access token into `.env` as `HUBSPOT_ACCESS_TOKEN`
4. Tune `quote_stage_labels` in `config/ops_audit.yaml` to match your pipeline stage names

## Orders (for now)

Until your Perplexity order-capture tool has an API, drop a JSON array at `data/orders.json`:

```json
[
  {
    "id": "ORD-1001",
    "customer": "Acme Studio",
    "status": "paid",
    "paid_at": "2026-08-02T10:00:00+00:00",
    "updated_at": "2026-08-02T10:00:00+00:00",
    "deal_id": null,
    "amount": 420.0
  }
]
```

Later: swap `orders.source` for an HTTP client pointing at that tool (same `Order` shape).

## Cursor MCP (agent tools)

Run as an MCP server:

```bash
ops-audit --mcp
```

Or in Cursor MCP config (stdio example):

```json
{
  "mcpServers": {
    "ops-audit": {
      "command": "ops-audit",
      "args": ["--mcp"],
      "env": {
        "HUBSPOT_ACCESS_TOKEN": "pat-..."
      }
    }
  }
}
```

Tools:

- `run_ops_audit_tool` — run the audit, return digest + structured exceptions
- `get_audit_config` — show SLAs / heuristics (no secrets)

### Suggested Automation prompt (messaging later)

> Run `run_ops_audit_tool`. Summarize only exceptions. If all clear, say so. Do not message customers. Do not change HubSpot. Output the digest text.

When you add Discord/Telegram, keep this agent as-is and add a notify MCP that posts the digest string.

## Tests

```bash
pytest -q
```

## Layout

```
ops_audit/          # audit engine, HubSpot client, MCP, CLI
config/             # YAML SLAs + stage heuristics
data/               # orders JSON (sample + live)
tests/
```
