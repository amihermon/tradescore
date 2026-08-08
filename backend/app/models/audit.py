"""Immutable audit trail. Rows are inserted, never updated or deleted — this
table is a sellable compliance artifact (evidence of reasonable care under
19 CFR 111 / 19 USC 1592), so treat every write to it as append-only."""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class AuditLogEntry(Base):
    __tablename__ = "audit_log_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)

    # e.g. "hts_suggestion.override", "line_item.approve", "shipment.export",
    # "pga_flag.acknowledge", "ai_call.executed", "pga_trigger.edit"
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity_type: Mapped[str] = mapped_column(String(64))  # "shipment_entry" | "line_item" | ...
    entity_id: Mapped[str] = mapped_column(String(64), index=True)

    # Full before/after or request/response payload — whatever crossed the
    # boundary. Required, not optional, per compliance sign-off.
    payload: Mapped[dict] = mapped_column(JSON)
    reason: Mapped[str | None] = mapped_column(String(1024))  # required for overrides

    destination_platform: Mapped[str | None] = mapped_column(String(64))  # for export actions: "cargowise" | "descartes" | "webhook:<url-host>"

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
