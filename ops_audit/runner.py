from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from ops_audit.audit import run_audit
from ops_audit.config import AuditConfig, load_config
from ops_audit.digest import exceptions_payload, format_digest
from ops_audit.hubspot_client import HubSpotClient
from ops_audit.models import Deal
from ops_audit.orders import load_orders


def run_ops_audit(
    cfg: AuditConfig | None = None,
    *,
    config_path: str | Path | None = None,
    skip_hubspot: bool = False,
    deals_fixture: list[Deal] | None = None,
) -> dict:
    """Pull HubSpot + orders, run exception rules, return structured digest."""
    cfg = cfg or load_config(config_path)
    now = datetime.now(timezone.utc)

    if deals_fixture is not None:
        deals = deals_fixture
    elif skip_hubspot:
        deals = []
    else:
        with HubSpotClient(cfg) as hs:
            deals = hs.list_open_deals()

    orders = load_orders(cfg)
    exceptions = run_audit(deals, orders, cfg, now=now)
    payload = exceptions_payload(exceptions)
    payload["meta"] = {
        "deals_scanned": len(deals),
        "orders_scanned": len(orders),
        "generated_at": now.isoformat(),
        "sla": asdict(cfg.sla),
    }
    return payload


def print_digest(payload: dict, *, as_json: bool = False) -> str:
    if as_json:
        text = json.dumps(payload, indent=2)
    else:
        text = payload.get("digest") or format_digest([])
    print(text)
    return text
