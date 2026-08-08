"""Shared helper: every value that crosses the integration boundary gets an
audit_log_entries row. This is required for broker compliance records, not
optional — every adapter call in this package routes through here."""
import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLogEntry


def record_export(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    shipment_id: uuid.UUID,
    destination_platform: str,
    payload: dict,
) -> AuditLogEntry:
    entry = AuditLogEntry(
        tenant_id=tenant_id,
        user_id=user_id,
        action="shipment.export",
        entity_type="shipment_entry",
        entity_id=str(shipment_id),
        destination_platform=destination_platform,
        payload=payload,
    )
    db.add(entry)
    db.flush()
    return entry
