from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ops_audit.config import AuditConfig
from ops_audit.models import Order, parse_hs_datetime


def load_orders(cfg: AuditConfig) -> list[Order]:
    if cfg.orders.source == "none":
        return []
    if cfg.orders.source != "json":
        raise ValueError(f"Unsupported orders source: {cfg.orders.source}")
    path = Path(cfg.orders.path)
    if not path.exists():
        return []
    with path.open() as f:
        data = json.load(f)
    rows = data if isinstance(data, list) else data.get("orders", [])
    return [_to_order(row) for row in rows]


def _to_order(row: dict[str, Any]) -> Order:
    amount = row.get("amount")
    try:
        amount_f = float(amount) if amount is not None else None
    except (TypeError, ValueError):
        amount_f = None
    return Order(
        id=str(row.get("id") or row.get("order_id") or ""),
        customer=str(row.get("customer") or row.get("name") or "Unknown"),
        status=str(row.get("status") or "unknown").lower(),
        paid_at=parse_hs_datetime(row.get("paid_at")),
        updated_at=parse_hs_datetime(row.get("updated_at")),
        deal_id=str(row["deal_id"]) if row.get("deal_id") else None,
        amount=amount_f,
        url=row.get("url"),
        notes=row.get("notes"),
        raw=row,
    )
