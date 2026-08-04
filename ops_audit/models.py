from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def parse_hs_datetime(value: str | None) -> datetime | None:
    """Parse HubSpot timestamps (ms epoch or ISO)."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        ms = float(value)
        return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    text = str(value).strip()
    if text.isdigit():
        return datetime.fromtimestamp(int(text) / 1000.0, tz=timezone.utc)
    # ISO-ish
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class ExceptionKind(str, Enum):
    UNANSWERED = "unanswered"
    QUOTE_OVERDUE = "quote_overdue"
    PAID_IDLE = "paid_idle"
    INTAKE_IDLE = "intake_idle"


@dataclass
class Deal:
    id: str
    name: str
    stage: str
    stage_label: str = ""
    amount: float | None = None
    url: str = ""
    created_at: datetime | None = None
    last_modified: datetime | None = None
    last_activity: datetime | None = None
    last_email_received: datetime | None = None
    last_email_sent: datetime | None = None
    notes_last_contacted: datetime | None = None
    next_step: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class Order:
    id: str
    customer: str
    status: str
    paid_at: datetime | None = None
    updated_at: datetime | None = None
    deal_id: str | None = None
    amount: float | None = None
    url: str | None = None
    notes: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class OpsException:
    kind: ExceptionKind
    title: str
    reason: str
    next_action: str
    link: str | None = None
    age_hours: float | None = None
    source_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "title": self.title,
            "reason": self.reason,
            "next_action": self.next_action,
            "link": self.link,
            "age_hours": round(self.age_hours, 1) if self.age_hours is not None else None,
            "source_id": self.source_id,
        }
