from __future__ import annotations

import argparse
import sys

from ops_audit.runner import print_digest, run_ops_audit


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ops-audit",
        description="Ops follow-up audit: unanswered / quote overdue / paid idle",
    )
    p.add_argument(
        "-c",
        "--config",
        default=None,
        help="Path to ops_audit.yaml (default: config/ops_audit.yaml)",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON instead of text digest",
    )
    p.add_argument(
        "--skip-hubspot",
        action="store_true",
        help="Skip HubSpot API (orders-only / offline fixtures)",
    )
    p.add_argument(
        "--mcp",
        action="store_true",
        help="Run as MCP stdio server for Cursor",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.mcp:
        from ops_audit.mcp_server import run_mcp

        run_mcp(config_path=args.config)
        return 0

    try:
        payload = run_ops_audit(config_path=args.config, skip_hubspot=args.skip_hubspot)
    except Exception as exc:  # noqa: BLE001 — CLI surface
        print(f"ops-audit error: {exc}", file=sys.stderr)
        return 1
    print_digest(payload, as_json=args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
