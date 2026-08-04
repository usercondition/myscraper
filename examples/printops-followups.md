# Print Ops → Follow-ups (drop-in for HubSpotHost)

This cloud agent can push to `myscraper` but **not** to `usercondition/HubSpotHost`.
Paste the snippets below into Print Operations when you continue that repo
(locally, or once Perplexity / Cursor has write access there).

Goal: a **Follow-ups** menu item on
https://hubspothost-production.up.railway.app/#/ that triggers the ops-audit
Cursor Automation (or Agents API) on demand.

## Architecture

```
Print Ops "Follow-ups" button
   → POST /api/ops-check   (owner access code required)
        → POST CURSOR_AUTOMATION_WEBHOOK_URL  (Railway secret)
             → Cursor Automation runs ops-audit MCP
                  → digest returned / stored for the page
```

Never put the Cursor webhook URL or HubSpot token in browser JS.

## 1. Railway env

```text
CURSOR_AUTOMATION_WEBHOOK_URL=https://api.cursor.com/...   # from Automations → webhook
CURSOR_AUTOMATION_WEBHOOK_SECRET=optional-shared-secret
```

## 2. Server route (`server/routes.ts`)

Add near other owner routes (after the access-code gate helpers):

```ts
app.post("/api/ops-check", async (req, res) => {
  if (rejectUnsecuredIntake(req, res)) return;

  const webhook = process.env.CURSOR_AUTOMATION_WEBHOOK_URL?.trim();
  if (!webhook) {
    return res.status(503).json({
      ok: false,
      error: "CURSOR_AUTOMATION_WEBHOOK_URL is not configured",
    });
  }

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  const secret = process.env.CURSOR_AUTOMATION_WEBHOOK_SECRET?.trim();
  if (secret) headers.Authorization = `Bearer ${secret}`;

  try {
    const upstream = await fetch(webhook, {
      method: "POST",
      headers,
      body: JSON.stringify({
        source: "print-ops",
        triggeredAt: new Date().toISOString(),
        prompt:
          "Run run_ops_audit_tool. Summarize only exceptions. If all clear, say so. Do not message customers. Do not change HubSpot.",
      }),
    });
    const text = await upstream.text();
    let body: unknown = text;
    try {
      body = JSON.parse(text);
    } catch {
      /* keep text */
    }
    return res.status(upstream.ok ? 200 : 502).json({
      ok: upstream.ok,
      status: upstream.status,
      result: body,
    });
  } catch (error) {
    return res.status(502).json({
      ok: false,
      error: error instanceof Error ? error.message : "Webhook failed",
    });
  }
});
```

## 3. Nav item (`client/src/components/shell.tsx`)

```ts
import { BellRing } from "lucide-react";

// inside NAV:
{
  href: "/follow-ups",
  label: "Follow-ups",
  icon: BellRing,
  testId: "link-nav-follow-ups",
  group: "Daily work",
},
```

## 4. Page (`client/src/pages/follow-ups.tsx`)

Minimal page: unlock with the existing owner access code, call
`POST /api/ops-check` with header `x-paid-order-access-code`, show the digest
JSON/text. Reuse the same access-code pattern as `performance.tsx` /
`order-links.tsx`.

## 5. Wire the route (`client/src/App.tsx`)

```ts
import FollowUps from "@/pages/follow-ups";
// inside ShellRoutes Switch:
<Route path="/follow-ups" component={FollowUps} />
```

## 6. Cursor Automation

1. Open https://cursor.com/automations
2. Create an automation with MCP tool `ops-audit` (`ops-audit --mcp`)
3. Prompt: see README “Suggested Automation prompt”
4. Enable **webhook trigger** and paste the URL into Railway as
   `CURSOR_AUTOMATION_WEBHOOK_URL`

## Meanwhile (works today without the UI)

```bash
export HUBSPOT_ACCESS_TOKEN=...
export PRINTOPS_ACCESS_CODE=...
ops-audit
# or
ops-audit --mcp
```

Paid-stage idle already runs against HubSpot Print Orders deals even if
`orders.source` stays `json` / `none`.
