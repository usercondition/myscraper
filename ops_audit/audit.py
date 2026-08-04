from __future__ import annotations

from datetime import datetime, timezone

from ops_audit.config import AuditConfig
from ops_audit.models import Deal, ExceptionKind, OpsException, Order


def _hours_since(when: datetime | None, now: datetime) -> float | None:
    if when is None:
        return None
    return (now - when).total_seconds() / 3600.0


def _label_matches(label: str, needles: list[str]) -> bool:
    low = (label or "").lower()
    return any(n.lower() in low for n in needles)


def _should_skip_deal(deal: Deal, cfg: AuditConfig) -> bool:
    return _label_matches(deal.stage_label or deal.stage, cfg.hubspot.skip_stage_labels)


def find_unanswered(deals: list[Deal], cfg: AuditConfig, now: datetime) -> list[OpsException]:
    """Inbound email newer than last outbound reply, past unanswered SLA."""
    out: list[OpsException] = []
    for deal in deals:
        if _should_skip_deal(deal, cfg):
            continue
        received = deal.last_email_received
        sent = deal.last_email_sent
        if received is None:
            continue
        # Unanswered if never sent, or last received is after last sent
        if sent is not None and sent >= received:
            continue
        age = _hours_since(received, now)
        if age is None or age < cfg.sla.unanswered_hours:
            continue
        out.append(
            OpsException(
                kind=ExceptionKind.UNANSWERED,
                title=deal.name,
                reason=f"Inbound email unanswered for ~{age:.0f}h (SLA {cfg.sla.unanswered_hours:g}h)",
                next_action="Reply to the latest email or log a note / snooze in HubSpot",
                link=deal.url,
                age_hours=age,
                source_id=deal.id,
            )
        )
    return out


def find_quote_overdue(deals: list[Deal], cfg: AuditConfig, now: datetime) -> list[OpsException]:
    """Deal stage looks like quote/proposal and has been idle past SLA."""
    out: list[OpsException] = []
    for deal in deals:
        if _should_skip_deal(deal, cfg):
            continue
        if not _label_matches(deal.stage_label or deal.stage, cfg.hubspot.quote_stage_labels):
            continue
        anchor = deal.last_activity or deal.last_modified or deal.created_at
        age = _hours_since(anchor, now)
        if age is None or age < cfg.sla.quote_overdue_hours:
            continue
        out.append(
            OpsException(
                kind=ExceptionKind.QUOTE_OVERDUE,
                title=deal.name,
                reason=(
                    f"Stage '{deal.stage_label or deal.stage}' idle ~{age:.0f}h "
                    f"(SLA {cfg.sla.quote_overdue_hours:g}h)"
                ),
                next_action="Send the quote/proposal or update the deal stage",
                link=deal.url,
                age_hours=age,
                source_id=deal.id,
            )
        )
    return out


def find_paid_idle(
    orders: list[Order],
    deals: list[Deal],
    cfg: AuditConfig,
    now: datetime,
) -> list[OpsException]:
    """Paid/processing orders with no recent movement."""
    deals_by_id = {d.id: d for d in deals}
    out: list[OpsException] = []
    paid = {s.lower() for s in cfg.orders.paid_statuses}
    idle = {s.lower() for s in cfg.orders.idle_statuses}
    intake = {"pending_review", "awaiting_client"}

    for order in orders:
        if order.status not in idle:
            continue
        # Intake queue rows use a tighter SLA and a distinct kind
        if order.status in intake:
            continue
        if order.status not in paid and order.paid_at is None:
            continue
        anchor = order.updated_at or order.paid_at
        age = _hours_since(anchor, now)
        if age is None or age < cfg.sla.paid_idle_hours:
            continue

        deal = deals_by_id.get(order.deal_id) if order.deal_id else None
        # If linked deal moved very recently, skip
        if deal and deal.last_activity:
            deal_age = _hours_since(deal.last_activity, now)
            if deal_age is not None and deal_age < cfg.sla.paid_idle_hours:
                continue

        title = f"{order.customer} — order {order.id}"
        link = order.url or (deal.url if deal else None)
        out.append(
            OpsException(
                kind=ExceptionKind.PAID_IDLE,
                title=title,
                reason=(
                    f"Status '{order.status}' with no movement ~{age:.0f}h "
                    f"(SLA {cfg.sla.paid_idle_hours:g}h)"
                ),
                next_action="Process fulfillment / advance stage / ping customer with next step",
                link=link,
                age_hours=age,
                source_id=order.id,
            )
        )
    return out


def find_paid_idle_deals(deals: list[Deal], cfg: AuditConfig, now: datetime) -> list[OpsException]:
    """Print Ops paid stages sitting idle in HubSpot (Deposit Received, etc.)."""
    out: list[OpsException] = []
    for deal in deals:
        if _should_skip_deal(deal, cfg):
            continue
        label = deal.stage_label or deal.stage
        if not _label_matches(label, cfg.hubspot.paid_stage_labels):
            continue
        # Prefer activity; fall back to last modified / created
        anchor = deal.last_activity or deal.last_modified or deal.created_at
        age = _hours_since(anchor, now)
        if age is None or age < cfg.sla.paid_idle_hours:
            continue
        out.append(
            OpsException(
                kind=ExceptionKind.PAID_IDLE,
                title=deal.name,
                reason=(
                    f"Paid stage '{label}' idle ~{age:.0f}h "
                    f"(SLA {cfg.sla.paid_idle_hours:g}h)"
                ),
                next_action="Advance fulfillment, attach CTB / costs, or ship / update HubSpot stage",
                link=deal.url,
                age_hours=age,
                source_id=deal.id,
            )
        )
    return out


def find_intake_idle(orders: list[Order], cfg: AuditConfig, now: datetime) -> list[OpsException]:
    """Print Ops order-link intakes stuck awaiting client or owner review."""
    out: list[OpsException] = []
    for order in orders:
        if order.status not in {"pending_review", "awaiting_client"}:
            continue
        anchor = order.updated_at or order.paid_at
        age = _hours_since(anchor, now)
        if age is None or age < cfg.sla.intake_idle_hours:
            continue
        if order.status == "pending_review":
            next_action = "Open Review queue, verify payment, create the HubSpot Print Order"
        else:
            next_action = "Nudge the buyer to finish the client order link, or expire and resend"
        out.append(
            OpsException(
                kind=ExceptionKind.INTAKE_IDLE,
                title=f"{order.customer} — intake {order.id}",
                reason=(
                    f"Intake status '{order.status}' idle ~{age:.0f}h "
                    f"(SLA {cfg.sla.intake_idle_hours:g}h)"
                ),
                next_action=next_action,
                link=order.url,
                age_hours=age,
                source_id=order.id,
            )
        )
    return out


def run_audit(
    deals: list[Deal],
    orders: list[Order],
    cfg: AuditConfig,
    now: datetime | None = None,
) -> list[OpsException]:
    now = now or datetime.now(timezone.utc)
    deal_paid = find_paid_idle_deals(deals, cfg, now)
    order_paid = find_paid_idle(orders, deals, cfg, now)
    # Prefer deal-based paid idle when the same HubSpot deal id appears in both
    deal_paid_ids = {e.source_id for e in deal_paid}
    order_paid = [
        e
        for e in order_paid
        if not (
            # order.deal_id may be encoded in notes/url; also skip identical source ids
            e.source_id in deal_paid_ids
        )
    ]
    # Drop order exceptions whose linked deal already flagged
    filtered_order_paid: list[OpsException] = []
    orders_by_id = {o.id: o for o in orders}
    for exc in order_paid:
        order = orders_by_id.get(exc.source_id or "")
        if order and order.deal_id and order.deal_id in deal_paid_ids:
            continue
        filtered_order_paid.append(exc)

    exceptions = [
        *find_unanswered(deals, cfg, now),
        *find_quote_overdue(deals, cfg, now),
        *deal_paid,
        *filtered_order_paid,
        *find_intake_idle(orders, cfg, now),
    ]
    # Worst first
    exceptions.sort(key=lambda e: e.age_hours or 0, reverse=True)
    return exceptions[: cfg.max_exceptions]
