"""MCP stdio server so Cursor Automations/agents can run the ops audit.

Tools:
  - run_ops_audit: pull HubSpot + orders, return digest + structured exceptions
  - get_audit_config: show SLA / stage heuristics (no secrets)
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from mcp.server.fastmcp import FastMCP

from ops_audit.config import load_config
from ops_audit.runner import run_ops_audit

mcp = FastMCP("ops-audit")
_config_path: str | None = None


def run_mcp(config_path: str | None = None) -> None:
    global _config_path
    _config_path = config_path
    mcp.run(transport="stdio")


@mcp.tool()
def run_ops_audit_tool(skip_hubspot: bool = False) -> dict[str, Any]:
    """Run the ops follow-up audit.

    Flags unanswered emails, quote-overdue deals, and paid-but-idle orders.
    Returns a text digest plus structured exceptions. Messaging is out of scope —
    the caller (Automation / agent) decides where to send the digest.
    """
    return run_ops_audit(config_path=_config_path, skip_hubspot=skip_hubspot)


@mcp.tool()
def get_audit_config() -> dict[str, Any]:
    """Return current audit SLA and HubSpot/order heuristics (no secrets)."""
    cfg = load_config(_config_path)
    return {
        "max_exceptions": cfg.max_exceptions,
        "sla": asdict(cfg.sla),
        "hubspot": {
            "quote_stage_labels": cfg.hubspot.quote_stage_labels,
            "skip_stage_labels": cfg.hubspot.skip_stage_labels,
            "deal_properties": cfg.hubspot.deal_properties,
            "portal_base_url": cfg.hubspot.portal_base_url,
            "access_token_env": cfg.hubspot.access_token_env,
        },
        "orders": asdict(cfg.orders),
    }
