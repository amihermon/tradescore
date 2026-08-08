"""Generic REST/webhook adapter for brokerages with an in-house or custom
system: POSTs normalized JSON to a configured URL instead of producing a
platform-specific file."""
import uuid

import httpx

from app.integration.adapters.base import ExportAdapter, ExportResult
from app.models.shipment import ShipmentEntry


class WebhookExportAdapter(ExportAdapter):
    platform_name = "webhook"

    def __init__(self, webhook_url: str, shared_secret: str | None = None, timeout: float = 10.0):
        self.webhook_url = webhook_url
        self.shared_secret = shared_secret
        self.timeout = timeout

    def _to_json(self, shipment: ShipmentEntry) -> dict:
        return {
            "shipment_id": str(shipment.id),
            "importer_of_record": shipment.importer_of_record,
            "seller": shipment.seller,
            "buyer": shipment.buyer,
            "incoterms": shipment.incoterms,
            "total_value": float(shipment.total_value) if shipment.total_value is not None else None,
            "currency": shipment.currency,
            "review_status": shipment.review_status.value,
            "line_items": [
                {
                    "line_number": li.line_number,
                    "description": li.description,
                    "quantity": float(li.quantity) if li.quantity is not None else None,
                    "unit_of_measure": li.unit_of_measure,
                    "unit_price": float(li.unit_price) if li.unit_price is not None else None,
                    "country_of_origin": li.country_of_origin,
                    "final_hts_code": li.final_hts_code,
                    "approved": li.approved,
                }
                for li in shipment.line_items if li.approved
            ],
        }

    def export(self, shipment: ShipmentEntry) -> ExportResult:
        body = self._to_json(shipment)
        headers = {"Content-Type": "application/json"}
        if self.shared_secret:
            headers["X-Tradescore-Signature"] = self.shared_secret
        try:
            resp = httpx.post(self.webhook_url, json=body, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
            delivered, detail = True, f"HTTP {resp.status_code}"
        except httpx.HTTPError as exc:
            delivered, detail = False, str(exc)

        host = httpx.URL(self.webhook_url).host
        return ExportResult(
            destination_platform=f"webhook:{host}",
            payload=body,
            delivered=delivered,
            detail=detail,
        )
