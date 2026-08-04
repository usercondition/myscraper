from __future__ import annotations

from typing import Any

import httpx

from ops_audit.config import AuditConfig, hubspot_token
from ops_audit.models import Deal, parse_hs_datetime

HUBSPOT_API = "https://api.hubapi.com"


class HubSpotClient:
    def __init__(self, cfg: AuditConfig, token: str | None = None, client: httpx.Client | None = None):
        self.cfg = cfg
        self.token = token or hubspot_token(cfg)
        self._client = client or httpx.Client(
            base_url=HUBSPOT_API,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )
        self._owns_client = client is None
        self._stage_labels: dict[str, str] | None = None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> HubSpotClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _get(self, path: str, **params: Any) -> dict[str, Any]:
        r = self._client.get(path, params=params)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        r = self._client.post(path, json=body)
        r.raise_for_status()
        return r.json()

    def stage_label_map(self) -> dict[str, str]:
        """Map dealstage internal id -> label across pipelines."""
        if self._stage_labels is not None:
            return self._stage_labels
        data = self._get("/crm/v3/pipelines/deals")
        labels: dict[str, str] = {}
        for pipeline in data.get("results", []):
            for stage in pipeline.get("stages", []):
                sid = stage.get("id")
                label = stage.get("label") or sid
                if sid:
                    labels[sid] = label
        self._stage_labels = labels
        return labels

    def list_open_deals(self, limit: int = 100) -> list[Deal]:
        """List deals, optionally filtered to the Print Orders pipeline."""
        labels = self.stage_label_map()
        pipeline_id = self.cfg.hubspot.pipeline_id
        if pipeline_id:
            return self._search_pipeline_deals(pipeline_id, labels, limit=limit)
        return self._list_all_deals(labels, limit=limit)

    def _list_all_deals(self, labels: dict[str, str], limit: int) -> list[Deal]:
        props = ",".join(self.cfg.hubspot.deal_properties)
        results: list[dict[str, Any]] = []
        after: str | None = None
        while len(results) < limit:
            params: dict[str, Any] = {
                "limit": min(100, limit - len(results)),
                "properties": props,
            }
            if after:
                params["after"] = after
            page = self._get("/crm/v3/objects/deals", **params)
            results.extend(page.get("results", []))
            after = (page.get("paging") or {}).get("next", {}).get("after")
            if not after:
                break
        return [self._to_deal(row, labels) for row in results]

    def _search_pipeline_deals(
        self, pipeline_id: str, labels: dict[str, str], limit: int
    ) -> list[Deal]:
        """Search deals in one pipeline (matches Print Ops HubSpotHost behavior)."""
        results: list[dict[str, Any]] = []
        after: str | None = None
        while len(results) < limit:
            body: dict[str, Any] = {
                "filterGroups": [
                    {
                        "filters": [
                            {
                                "propertyName": "pipeline",
                                "operator": "EQ",
                                "value": pipeline_id,
                            }
                        ]
                    }
                ],
                "properties": list(self.cfg.hubspot.deal_properties),
                "sorts": [{"propertyName": "hs_lastmodifieddate", "direction": "DESCENDING"}],
                "limit": min(100, limit - len(results)),
            }
            if after:
                body["after"] = after
            page = self._post("/crm/v3/objects/deals/search", body)
            results.extend(page.get("results", []))
            after = (page.get("paging") or {}).get("next", {}).get("after")
            if not after:
                break
        return [self._to_deal(row, labels) for row in results]

    def _to_deal(self, row: dict[str, Any], labels: dict[str, str]) -> Deal:
        props = row.get("properties") or {}
        stage_id = props.get("dealstage") or ""
        deal_id = str(row.get("id"))
        amount_raw = props.get("amount")
        amount = None
        if amount_raw not in (None, ""):
            try:
                amount = float(amount_raw)
            except ValueError:
                amount = None

        # Portal deal URL (works for most portals; record id is enough to open)
        url = f"{self.cfg.hubspot.portal_base_url.rstrip('/')}/contacts/objects/0-3/{deal_id}"

        return Deal(
            id=deal_id,
            name=props.get("dealname") or f"Deal {deal_id}",
            stage=stage_id,
            stage_label=labels.get(stage_id, stage_id),
            amount=amount,
            url=url,
            created_at=parse_hs_datetime(props.get("createdate")),
            last_modified=parse_hs_datetime(props.get("hs_lastmodifieddate")),
            last_activity=parse_hs_datetime(props.get("hs_last_activity_date")),
            last_email_received=parse_hs_datetime(props.get("hs_last_email_received_date")),
            last_email_sent=parse_hs_datetime(props.get("hs_last_email_sent_date")),
            notes_last_contacted=parse_hs_datetime(props.get("notes_last_contacted")),
            next_step=props.get("hs_next_step") or None,
            raw=row,
        )
