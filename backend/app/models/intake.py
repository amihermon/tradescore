"""raw_intake: the unmodified original of every document that enters the
system, written before any AI processing touches it. Nothing here is ever
edited after creation — corrections happen downstream on ShipmentEntry."""
import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class IntakeSource(str, PyEnum):
    EMAIL = "email"
    PORTAL = "portal"


class RawIntake(Base):
    __tablename__ = "raw_intakes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)

    source: Mapped[IntakeSource] = mapped_column(Enum(IntakeSource))
    sender: Mapped[str | None] = mapped_column(String(320))          # email address or portal user id
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    raw_text: Mapped[str] = mapped_column(Text)                       # email body / pasted text
    attachment_names: Mapped[list] = mapped_column(JSON, default=list)
    attachment_s3_keys: Mapped[list] = mapped_column(JSON, default=list)   # original files, untouched
    extracted_attachment_text: Mapped[dict] = mapped_column(JSON, default=dict)  # {filename: text}, OCR/parse output kept separate from raw_text

    processed: Mapped[bool] = mapped_column(default=False)
    shipment_entry_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("shipment_entries.id"))
