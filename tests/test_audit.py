from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from ops_audit.audit import run_audit
from ops_audit.config import AuditConfig, SlaConfig, HubSpotConfig, OrdersConfig
from ops_audit.models import Deal, ExceptionKind, Order, parse_hs_datetime
from ops_audit.digest import format_digest
from ops_audit.orders import load_orders, rows_to_orders
from ops_audit.printops import load_printops_orders
from ops_audit.hubspot_client import HubSpotClient


NOW = datetime(2026, 8, 4, 12, 0, tzinfo=timezone.utc)


def _cfg(**kwargs) -> AuditConfig:
    return AuditConfig(
        max_exceptions=10,
        sla=SlaConfig(
            unanswered_hours=24,
            quote_overdue_hours=48,
            paid_idle_hours=24,
            intake_idle_hours=12,
        ),
        hubspot=HubSpotConfig(
            quote_stage_labels=["quote", "proposal"],
            paid_stage_labels=["deposit received", "in production"],
            pipeline_id="default",
        ),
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


def test_paid_idle_printops_hubspot_stage():
    deals = [
        Deal(
            id="100",
            name="PO-20260801 marketplace mini",
            stage="4096856781",
            stage_label="Deposit Received",
            last_activity=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
            url="https://app.hubspot.com/contacts/objects/0-3/100",
        ),
        Deal(
            id="101",
            name="Fresh deposit",
            stage="4096856781",
            stage_label="Deposit Received",
            last_activity=datetime(2026, 8, 4, 10, 0, tzinfo=timezone.utc),
        ),
        Deal(
            id="102",
            name="Already shipped",
            stage="shipped",
            stage_label="Shipped",
            last_activity=datetime(2026, 7, 1, 10, 0, tzinfo=timezone.utc),
        ),
    ]
    ex = run_audit(deals, [], _cfg(), now=NOW)
    assert len(ex) == 1
    assert ex[0].kind == ExceptionKind.PAID_IDLE
    assert ex[0].source_id == "100"
    assert "Deposit Received" in ex[0].reason


def test_intake_idle_from_printops_queue():
    orders = [
        Order(
            id="12",
            customer="Buyer A",
            status="pending_review",
            updated_at=datetime(2026, 8, 3, 10, 0, tzinfo=timezone.utc),
            url="https://hubspothost-production.up.railway.app/#/orders",
        ),
        Order(
            id="13",
            customer="Buyer B",
            status="awaiting_client",
            updated_at=datetime(2026, 8, 4, 10, 0, tzinfo=timezone.utc),
        ),
    ]
    ex = run_audit([], orders, _cfg(), now=NOW)
    assert len(ex) == 1
    assert ex[0].kind == ExceptionKind.INTAKE_IDLE
    assert ex[0].source_id == "12"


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


def test_rows_to_orders_nested():
    orders = rows_to_orders({"orders": [{"id": "1", "customer": "X", "status": "paid"}]})
    assert orders[0].id == "1"


def test_printops_adapter_maps_links(monkeypatch):
    cfg = _cfg()
    cfg.orders.source = "printops"
    cfg.orders.printops_base_url = "https://printops.example"
    cfg.orders.access_token_env = "PRINTOPS_ACCESS_CODE"
    monkeypatch.setenv("PRINTOPS_ACCESS_CODE", "secret-code")

    payload = {
        "ok": True,
        "links": [
            {
                "id": 7,
                "status": "pending_review",
                "internalLabel": "PO-7",
                "clientFullName": "Ada Lovelace",
                "agreedAmount": "120.50",
                "submittedAt": "2026-08-03T10:00:00+00:00",
                "createdAt": "2026-08-02T10:00:00+00:00",
                "hubspotDealId": None,
                "itemDescription": "resin bust",
            }
        ],
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return payload

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.kwargs = kwargs

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, path, headers=None):
            assert path == "/api/order-links"
            assert headers["x-paid-order-access-code"] == "secret-code"
            return FakeResponse()

    with patch("ops_audit.printops.httpx.Client", FakeClient):
        orders = load_printops_orders(cfg)

    assert len(orders) == 1
    assert orders[0].id == "7"
    assert orders[0].customer == "Ada Lovelace"
    assert orders[0].status == "pending_review"
    assert orders[0].amount == 120.50


def test_hubspot_search_uses_pipeline():
    cfg = _cfg()
    posted: list[dict] = []

    class FakeClient:
        def get(self, path, params=None):
            assert path == "/crm/v3/pipelines/deals"
            r = MagicMock()
            r.raise_for_status = MagicMock()
            r.json.return_value = {
                "results": [
                    {
                        "stages": [
                            {"id": "4096856781", "label": "Deposit Received"},
                        ]
                    }
                ]
            }
            return r

        def post(self, path, json=None):
            assert path == "/crm/v3/objects/deals/search"
            posted.append(json)
            r = MagicMock()
            r.raise_for_status = MagicMock()
            r.json.return_value = {
                "results": [
                    {
                        "id": "55",
                        "properties": {
                            "dealname": "Test",
                            "dealstage": "4096856781",
                            "pipeline": "default",
                            "amount": "10",
                        },
                    }
                ]
            }
            return r

        def close(self):
            return None

    hs = HubSpotClient(cfg, token="x", client=FakeClient())
    deals = hs.list_open_deals()
    assert len(deals) == 1
    assert deals[0].stage_label == "Deposit Received"
    assert posted[0]["filterGroups"][0]["filters"][0]["value"] == "default"
