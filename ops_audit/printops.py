"""Print Operations (HubSpotHost) order-feed adapter.

Pulls the owner order-link queue so ops-audit can flag intakes stuck in
``awaiting_client`` or ``pending_review``. Paid HubSpot deals are still
checked via HubSpot ``paid_stage_labels`` — Print Ops writes those deals
at Deposit Received after owner approval.
"""

from __future__ import annotations

from typing import Any

import httpx

from ops_audit.config import AuditConfig, orders_access_token
from ops_audit.models import Order, parse_hs_datetime

ACCESS_HEADER = "x-paid-order-access-code"


def load_printops_orders(cfg: AuditConfig) -> list[Order]:
    base = (cfg.orders.printops_base_url or cfg.orders.url or "").rstrip("/")
    if not base:
        raise ValueError(
            "orders.source=printops requires orders.printops_base_url "
            "(e.g. https://hubspothost-production.up.railway.app)"
        )
    token = orders_access_token(cfg)
    if not token:
        raise RuntimeError(
            f"Missing Print Ops access code. Set {cfg.orders.access_token_env} "
            "to the same owner code used in Print Operations."
        )

    headers = {
        "Accept": "application/json",
        ACCESS_HEADER: token,
    }
    with httpx.Client(timeout=30.0, base_url=base) as client:
        r = client.get("/api/order-links", headers=headers)
        r.raise_for_status()
        payload = r.json()

    links = _extract_links(payload)
    return [_link_to_order(link, base) for link in links]


def _extract_links(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("links", "items", "results", "orders"):
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
    # Some responses nest under data
    data = payload.get("data")
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("links", "items", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []


def _link_to_order(link: dict[str, Any], base: str) -> Order:
    status = str(link.get("status") or "unknown").lower()
    customer = (
        link.get("clientFullName")
        or link.get("buyerNameHint")
        or link.get("clientUsername")
        or link.get("buyerUsernameHint")
        or link.get("internalLabel")
        or "Unknown"
    )
    link_id = str(link.get("id") or link.get("internalLabel") or "")
    amount_raw = link.get("agreedAmount") or link.get("amount")
    try:
        amount = float(str(amount_raw).replace("$", "").replace(",", "")) if amount_raw else None
    except (TypeError, ValueError):
        amount = None

    updated = (
        link.get("submittedAt")
        or link.get("decidedAt")
        or link.get("createdAt")
        or link.get("updated_at")
    )
    paid_at = link.get("submittedAt") or link.get("createdAt")
    deal_id = link.get("hubspotDealId") or link.get("deal_id")
    url = f"{base}/#/orders"

    # Normalize into the generic Order shape used by JSON/http sources
    return Order(
        id=link_id,
        customer=str(customer),
        status=status,
        paid_at=parse_hs_datetime(paid_at),
        updated_at=parse_hs_datetime(updated),
        deal_id=str(deal_id) if deal_id else None,
        amount=amount,
        url=url,
        notes=link.get("ownerNotes") or link.get("itemDescription"),
        raw=link,
    )

