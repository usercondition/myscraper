from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
import os


@dataclass
class SlaConfig:
    unanswered_hours: float = 24.0
    quote_overdue_hours: float = 48.0
    paid_idle_hours: float = 24.0
    # How long a Print Ops intake can sit in pending_review / awaiting_client
    intake_idle_hours: float = 12.0


@dataclass
class HubSpotConfig:
    """HubSpot private-app settings and pipeline heuristics."""

    access_token_env: str = "HUBSPOT_ACCESS_TOKEN"
    portal_base_url: str = "https://app.hubspot.com"
    # Match Print Operations (HubSpotHost): deals land in this pipeline id
    pipeline_id: str | None = "default"
    # Deal stage labels (case-insensitive substring match) that mean "waiting on quote"
    quote_stage_labels: list[str] = field(
        default_factory=lambda: [
            "quote",
            "proposal",
            "estimate",
        ]
    )
    # Paid / in-fulfillment stages from Print Ops → HubSpot Print Orders pipeline
    paid_stage_labels: list[str] = field(
        default_factory=lambda: [
            "deposit received",
            "in production",
            "printing",
            "producing",
            "packing",
            "packaging",
            "ready to ship",
            "ready for ship",
            "awaiting shipment",
            "ship",
        ]
    )
    # Stages to skip (won/lost/closed noise)
    skip_stage_labels: list[str] = field(
        default_factory=lambda: [
            "closed won",
            "closed lost",
            "lost",
            "shipped",
            "delivered",
            "complete",
            "completed",
        ]
    )
    deal_properties: list[str] = field(
        default_factory=lambda: [
            "dealname",
            "dealstage",
            "pipeline",
            "amount",
            "createdate",
            "hs_lastmodifieddate",
            "hs_last_activity_date",
            "notes_last_contacted",
            "hs_last_email_received_date",
            "hs_last_email_sent_date",
            "hs_next_step",
            "closedate",
        ]
    )


@dataclass
class OrdersConfig:
    """Orders source.

    - ``json``: local file (fixture / manual export)
    - ``http``: generic JSON array / ``{orders:[...]}`` at ``url``
    - ``printops``: Print Operations (HubSpotHost) owner APIs
    - ``none``: skip order feed (HubSpot paid-stage checks still run)
    """

    source: str = "json"  # json | http | printops | none
    path: str = "data/orders.json"
    url: str = ""
    # Env var holding a bearer token (http) or Print Ops owner access code (printops)
    access_token_env: str = "PRINTOPS_ACCESS_CODE"
    # Print Ops base URL, e.g. https://hubspothost-production.up.railway.app
    printops_base_url: str = "https://hubspothost-production.up.railway.app"
    paid_statuses: list[str] = field(
        default_factory=lambda: ["paid", "payment_received", "processing", "deposit_received"]
    )
    idle_statuses: list[str] = field(
        default_factory=lambda: [
            "paid",
            "payment_received",
            "pending",
            "processing",
            "deposit_received",
            "pending_review",
            "awaiting_client",
        ]
    )


@dataclass
class AuditConfig:
    max_exceptions: int = 10
    sla: SlaConfig = field(default_factory=SlaConfig)
    hubspot: HubSpotConfig = field(default_factory=HubSpotConfig)
    orders: OrdersConfig = field(default_factory=OrdersConfig)


def _merge_dataclass(dc_type: type, data: dict[str, Any] | None, **defaults: Any):
    raw = dict(defaults)
    if data:
        raw.update({k: v for k, v in data.items() if k in dc_type.__dataclass_fields__})
    # nested dataclasses
    if dc_type is AuditConfig:
        sla = _merge_dataclass(SlaConfig, (data or {}).get("sla"))
        hubspot = _merge_dataclass(HubSpotConfig, (data or {}).get("hubspot"))
        orders = _merge_dataclass(OrdersConfig, (data or {}).get("orders"))
        max_exceptions = raw.get("max_exceptions", 10)
        return AuditConfig(
            max_exceptions=max_exceptions, sla=sla, hubspot=hubspot, orders=orders
        )
    return dc_type(**{k: v for k, v in raw.items() if k in dc_type.__dataclass_fields__})


def load_config(path: str | Path | None = None) -> AuditConfig:
    load_dotenv()
    if path is None:
        for candidate in (
            Path("config/ops_audit.yaml"),
            Path("ops_audit.yaml"),
        ):
            if candidate.exists():
                path = candidate
                break
    if path is None:
        return AuditConfig()
    path = Path(path)
    with path.open() as f:
        data = yaml.safe_load(f) or {}
    return _merge_dataclass(AuditConfig, data)


def hubspot_token(cfg: AuditConfig) -> str:
    token = os.environ.get(cfg.hubspot.access_token_env, "").strip()
    if not token:
        raise RuntimeError(
            f"Missing HubSpot token. Set {cfg.hubspot.access_token_env} "
            "(Private App access token)."
        )
    return token


def orders_access_token(cfg: AuditConfig) -> str:
    return os.environ.get(cfg.orders.access_token_env, "").strip()
