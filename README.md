# Ops Follow-up Audit

Read-only second set of eyes for **HubSpot + Print Operations** (the Perplexity / Railway order command center). Flags exceptions only:

1. **Unanswered** — inbound email with no newer reply (default SLA: 24h)
2. **Quote overdue** — deal stage looks like quote/proposal and is idle (default: 48h)
3. **Paid idle** — Print Ops paid stages (`Deposit Received`, in production, packing, …) with no movement (default: 24h)
4. **Intake idle** — Print Ops order-link stuck in `awaiting_client` / `pending_review` (default: 12h)

Messaging (Discord/Telegram/Slack) is intentionally deferred. For now the agent prints a digest and exposes MCP tools Cursor can call.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# HUBSPOT_ACCESS_TOKEN=...
# PRINTOPS_ACCESS_CODE=...   # same owner code as Print Ops

cp config/ops_audit.example.yaml config/ops_audit.yaml

# Offline check (sample JSON orders only)
ops-audit --skip-hubspot

# Live HubSpot Print Orders pipeline (+ optional Print Ops intake queue)
ops-audit

# JSON for piping / agents
ops-audit --json
```

## How this links to Print Operations

Your Perplexity-built app ([Print Operations](https://hubspothost-production.up.railway.app/#/)) already:

- Captures paid Marketplace orders via **Order links** / conversation intake
- Creates HubSpot Contacts + Deals in the **Print Orders** pipeline at **Deposit Received**
- Tracks CTB plates, supplies, and performance

This agent does **not** replace that UI. It is the exception radar on top:

| Source | What we check |
|---|---|
| HubSpot deals in `pipeline_id: default` | Unanswered email, quote idle, paid-stage idle |
| Print Ops `GET /api/order-links` | Intakes idle in review / awaiting client |

Set in `.env` / config:

```yaml
orders:
  source: printops   # or json / http / none
  printops_base_url: https://hubspothost-production.up.railway.app
  access_token_env: PRINTOPS_ACCESS_CODE
```

Tune `hubspot.paid_stage_labels` to match your real stage names.

## HubSpot setup (read-only)

1. HubSpot → **Settings → Integrations → Private Apps → Create**
2. Scopes (minimum):
   - `crm.objects.deals.read`
   - `crm.schemas.deals.read` (pipelines/stage labels)
3. Copy the access token into `.env` as `HUBSPOT_ACCESS_TOKEN`
4. Confirm `pipeline_id` / stage label lists in `config/ops_audit.yaml`

## Cursor MCP (agent tools)

```bash
ops-audit --mcp
```

See `examples/cursor-mcp.json`. Tools:

- `run_ops_audit_tool` — run the audit, return digest + structured exceptions
- `get_audit_config` — show SLAs / heuristics (no secrets)

### Suggested Automation prompt

> Run `run_ops_audit_tool`. Summarize only exceptions. If all clear, say so. Do not message customers. Do not change HubSpot. Output the digest text.

### Trigger from Print Ops menu

This cloud agent **cannot push** to `usercondition/HubSpotHost` (no write permission). Use the drop-in guide:

→ [`examples/printops-followups.md`](examples/printops-followups.md)

That adds a **Follow-ups** nav item which POSTs your Cursor Automation webhook from the Railway app (secrets stay server-side).

## Tests

```bash
pytest -q
```

## Layout

```
ops_audit/          # audit engine, HubSpot + Print Ops clients, MCP, CLI
config/             # YAML SLAs + stage heuristics
data/               # orders JSON (sample + live)
examples/           # MCP config + Print Ops Follow-ups integration guide
tests/
```
