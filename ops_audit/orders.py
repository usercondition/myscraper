from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from ops_audit.config import AuditConfig, orders_access_token
from ops_audit.models import Order, parse_hs_datetime


def load_orders(cfg: AuditConfig) -> list[Order]:
    source = (cfg.orders.source or "json").lower()
    if source == "none":
        return []
    if source == "json":
        return _load_json_file(cfg.orders.path)
    if source == "http":
        return _load_http(cfg)
    if source == "printops":
        from ops_audit.printops import load_printops_orders

        return load_printops_orders(cfg)
    raise ValueError(f"Unsupported orders source: {cfg.orders.source}")


def _load_json_file(path_str: str) -> list[Order]:
    path = Path(path_str)
    if not path.exists():
        return []
    with path.open() as f:
        data = json.load(f)
    return rows_to_orders(data)


def _load_http(cfg: AuditConfig) -> list[Order]:
    url = (cfg.orders.url or "").strip()
    if not url:
        raise ValueError("orders.source=http requires orders.url")
    headers: dict[str, str] = {"Accept": "application/json"}
    token = orders_access_token(cfg)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(timeout=30.0) as client:
        r = client.get(url, headers=headers)
        r.raise_for_status()
        return rows_to_orders(r.json())


def rows_to_orders(data: Any) -> list[Order]:
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("orders") or data.get("links") or data.get("results") or []
    else:
        rows = []
    return [_to_order(row) for row in rows if isinstance(row, dict)]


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
