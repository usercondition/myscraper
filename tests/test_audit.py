from __future__ import annotations

from datetime import datetime, timezone

from ops_audit.audit import run_audit
from ops_audit.config import AuditConfig, SlaConfig, HubSpotConfig, OrdersConfig
from ops_audit.models import Deal, ExceptionKind, Order, parse_hs_datetime
from ops_audit.digest import format_digest
from ops_audit.orders import load_orders


NOW = datetime(2026, 8, 4, 12, 0, tzinfo=timezone.utc)


def _cfg(**kwargs) -> AuditConfig:
    return AuditConfig(
        max_exceptions=10,
        sla=SlaConfig(unanswered_hours=24, quote_overdue_hours=48, paid_idle_hours=24),
        hubspot=HubSpotConfig(quote_stage_labels=["quote", "proposal"]),
        orders=OrdersConfig(),
        **kwargs,
    )


def test_parse_hs_datetime_ms_and_iso():
    assert parse_hs_datetime("1722772800000") is not None
    assert parse_hs_datetime("2026-08-02T10:00:00+00:00") == datetime(
        2026, 8, 2, 10, 0, tzinfo=timezone.utc
    )


def test_unanswered_email():
    deals = [
        Deal(
            id="1",
            name="Needs reply",
            stage="appointmentscheduled",
            stage_label="Appointment Scheduled",
            last_email_received=datetime(2026, 8, 2, 10, 0, tzinfo=timezone.utc),
            last_email_sent=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
            url="https://example/1",
        ),
        Deal(
            id="2",
            name="Already replied",
            stage="appointmentscheduled",
            stage_label="Appointment Scheduled",
            last_email_received=datetime(2026, 8, 2, 10, 0, tzinfo=timezone.utc),
            last_email_sent=datetime(2026, 8, 3, 10, 0, tzinfo=timezone.utc),
        ),
    ]
    ex = run_audit(deals, [], _cfg(), now=NOW)
    assert len(ex) == 1
    assert ex[0].kind == ExceptionKind.UNANSWERED
    assert ex[0].title == "Needs reply"


def test_quote_overdue():
    deals = [
        Deal(
            id="3",
            name="Waiting on quote",
            stage="presentationscheduled",
            stage_label="Quote Sent Pending",
            last_activity=datetime(2026, 7, 30, 10, 0, tzinfo=timezone.utc),
            url="https://example/3",
        ),
        Deal(
            id="4",
            name="Fresh quote stage",
            stage="presentationscheduled",
            stage_label="Proposal",
            last_activity=datetime(2026, 8, 4, 8, 0, tzinfo=timezone.utc),
        ),
    ]
    # First deal label contains "quote" — but wait, "Quote Sent Pending" matches quote
    # Fresh one matches "proposal" but is too recent
    ex = run_audit(deals, [], _cfg(), now=NOW)
    kinds = {e.source_id: e.kind for e in ex}
    assert kinds.get("3") == ExceptionKind.QUOTE_OVERDUE
    assert "4" not in kinds


def test_paid_idle_orders():
    orders = [
        Order(
            id="ORD-1",
            customer="Acme",
            status="paid",
            paid_at=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
            updated_at=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
        ),
        Order(
            id="ORD-2",
            customer="Fresh",
            status="paid",
            paid_at=datetime(2026, 8, 4, 10, 0, tzinfo=timezone.utc),
            updated_at=datetime(2026, 8, 4, 10, 0, tzinfo=timezone.utc),
        ),
    ]
    ex = run_audit([], orders, _cfg(), now=NOW)
    assert len(ex) == 1
    assert ex[0].kind == ExceptionKind.PAID_IDLE
    assert "ORD-1" in ex[0].title or ex[0].source_id == "ORD-1"


def test_skip_closed_won():
    deals = [
        Deal(
            id="9",
            name="Won already",
            stage="closedwon",
            stage_label="Closed Won",
            last_email_received=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
            last_email_sent=None,
        )
    ]
    ex = run_audit(deals, [], _cfg(), now=NOW)
    assert ex == []


def test_digest_all_clear():
    text = format_digest([], now=NOW)
    assert "All clear" in text


def test_load_sample_orders(tmp_path):
    sample = tmp_path / "orders.json"
    sample.write_text(
        '[{"id":"A","customer":"C","status":"paid","paid_at":"2026-08-01T00:00:00Z"}]'
    )
    cfg = _cfg()
    cfg.orders.path = str(sample)
    orders = load_orders(cfg)
    assert len(orders) == 1
    assert orders[0].id == "A"
