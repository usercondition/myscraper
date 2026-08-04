from __future__ import annotations

from datetime import datetime, timezone

from ops_audit.models import OpsException


def format_digest(
    exceptions: list[OpsException],
    *,
    now: datetime | None = None,
    title: str = "Ops exceptions",
) -> str:
    now = now or datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    if not exceptions:
        return f"{title} ({stamp})\nAll clear — no overdue follow-ups."

    lines = [f"{title} ({stamp})", f"{len(exceptions)} item(s):", ""]
    for i, ex in enumerate(exceptions, 1):
        link = f" — {ex.link}" if ex.link else ""
        lines.append(f"{i}. [{ex.kind.value}] {ex.title}")
        lines.append(f"   Why: {ex.reason}")
        lines.append(f"   Next: {ex.next_action}{link}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def exceptions_payload(exceptions: list[OpsException]) -> dict:
    return {
        "count": len(exceptions),
        "all_clear": len(exceptions) == 0,
        "exceptions": [e.to_dict() for e in exceptions],
        "digest": format_digest(exceptions),
    }
