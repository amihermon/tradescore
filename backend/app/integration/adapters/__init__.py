"""Adapter registry: one interface (ExportAdapter), multiple implementations.
Add a new brokerage platform by implementing ExportAdapter and registering
it here — nothing else in the codebase needs to change."""
from app.integration.adapters.base import EntryFilingAdapter, ExportAdapter, ExportResult
from app.integration.adapters.field_mapping import FieldMapping
from app.integration.adapters.flatfile import FlatFileExportAdapter
from app.integration.adapters.webhook import WebhookExportAdapter


def get_adapter(platform: str, *, webhook_url: str | None = None, webhook_secret: str | None = None,
                mapping_override: dict | None = None) -> ExportAdapter:
    if platform == "cargowise":
        mapping = FieldMapping.from_tenant_config(mapping_override) if mapping_override else FieldMapping.cargowise_default()
        return FlatFileExportAdapter("cargowise", mapping, file_format="csv")
    if platform == "descartes":
        mapping = FieldMapping.from_tenant_config(mapping_override) if mapping_override else FieldMapping.descartes_default()
        return FlatFileExportAdapter("descartes", mapping, file_format="csv")
    if platform == "webhook":
        if not webhook_url:
            raise ValueError("webhook_url is required for the webhook adapter")
        return WebhookExportAdapter(webhook_url, shared_secret=webhook_secret)
    raise ValueError(f"Unknown export platform: {platform}")


__all__ = [
    "ExportAdapter", "ExportResult", "EntryFilingAdapter", "FieldMapping",
    "FlatFileExportAdapter", "WebhookExportAdapter", "get_adapter",
]
