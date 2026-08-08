"""Normalized internal 'shipment entry' data model — the spine of the whole
platform. Every integration adapter reads/writes this shape; every AI
suggestion attaches to a LineItem; every approval/override is recorded here
and mirrored into the audit log.

Nothing in this file transmits or files anything. review_status only ever
reaches EXPORTED_TO_FILING_PLATFORM via a human-approved export action
(see app/integration/adapters) — there is no autonomous path to that state.
"""
import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    JSON, DateTime, Enum, ForeignKey, Numeric, String, Text, func
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class ReviewStatus(str, PyEnum):
    NEW = "new"
    EXTRACTED = "extracted"
    AI_CLASSIFIED = "ai_classified"
    PGA_FLAGGED = "pga_flagged"
    PENDING_BROKER_REVIEW = "pending_broker_review"
    APPROVED = "approved"
    EXPORTED_TO_FILING_PLATFORM = "exported_to_filing_platform"


class RiskRating(str, PyEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ShipmentEntry(Base):
    __tablename__ = "shipment_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    raw_intake_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("raw_intakes.id"))

    importer_of_record: Mapped[str | None] = mapped_column(String(255))
    seller: Mapped[str | None] = mapped_column(String(255))
    buyer: Mapped[str | None] = mapped_column(String(255))
    incoterms: Mapped[str | None] = mapped_column(String(16))
    total_value: Mapped[float | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    review_status: Mapped[ReviewStatus] = mapped_column(Enum(ReviewStatus), default=ReviewStatus.NEW, index=True)
    risk_rating: Mapped[RiskRating | None] = mapped_column(Enum(RiskRating))
    risk_explanation: Mapped[str | None] = mapped_column(Text)

    # Set only when a broker (not the system) approves the entry as a whole.
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    line_items: Mapped[list["LineItem"]] = relationship(back_populates="shipment", cascade="all, delete-orphan")


class LineItem(Base):
    __tablename__ = "line_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    shipment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shipment_entries.id"), nullable=False, index=True)

    line_number: Mapped[int] = mapped_column(default=1)
    description: Mapped[str] = mapped_column(Text)
    quantity: Mapped[float | None] = mapped_column(Numeric(14, 3))
    unit_of_measure: Mapped[str | None] = mapped_column(String(32))
    unit_price: Mapped[float | None] = mapped_column(Numeric(14, 4))
    country_of_origin: Mapped[str | None] = mapped_column(String(2))  # ISO 3166-1 alpha-2

    # Broker sign-off, captured per line item as required by the spec.
    # approved=False + override_reason set means the broker rejected every
    # AI suggestion and is filing something else; that reason is mandatory
    # and mirrored to the audit log.
    approved: Mapped[bool] = mapped_column(default=False)
    override_reason: Mapped[str | None] = mapped_column(Text)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # The HTS code actually selected by the broker, which may equal a
    # suggestion's code or be a manual entry — this is the only field the
    # integration layer reads for export.
    final_hts_code: Mapped[str | None] = mapped_column(String(16))

    shipment: Mapped["ShipmentEntry"] = relationship(back_populates="line_items")
    hts_suggestions: Mapped[list["HTSSuggestion"]] = relationship(back_populates="line_item", cascade="all, delete-orphan")
    pga_flags: Mapped[list["PGAFlag"]] = relationship(back_populates="line_item", cascade="all, delete-orphan")
    adcvd_flags: Mapped[list["ADCVDFlag"]] = relationship(back_populates="line_item", cascade="all, delete-orphan")


class HTSSuggestion(Base):
    """One of the top-3 AI-suggested HTS codes for a line item. Never
    auto-applied — 'suggested', never 'determined'."""
    __tablename__ = "hts_suggestions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    line_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("line_items.id"), nullable=False, index=True)

    rank: Mapped[int] = mapped_column()  # 1..3
    hts_code: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column()  # 0..1
    rationale: Mapped[str] = mapped_column(Text)
    # Must point at a retrieved source row; enforced in app/ai/classification.py
    citation_source_type: Mapped[str] = mapped_column(String(32))  # "hts_reference" | "cross_ruling"
    citation_source_id: Mapped[str] = mapped_column(String(64))
    citation_excerpt: Mapped[str] = mapped_column(Text)

    ai_call_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_call_logs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    line_item: Mapped["LineItem"] = relationship(back_populates="hts_suggestions")


class PGAFlag(Base):
    """Suggested PGA (FDA/USDA-APHIS/CPSC/EPA/...) requirement. Broker must
    acknowledge/override; never blocks or auto-files anything."""
    __tablename__ = "pga_flags"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    line_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("line_items.id"), nullable=False, index=True)

    agency: Mapped[str] = mapped_column(String(16))  # FDA, USDA_APHIS, CPSC, EPA, ...
    requirement: Mapped[str] = mapped_column(String(255))  # e.g. "FDA cosmetics facility registration"
    triggering_language: Mapped[str] = mapped_column(Text)  # highlighted excerpt from the line item description
    pga_trigger_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pga_triggers.id"))

    acknowledged: Mapped[bool] = mapped_column(default=False)
    acknowledged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    override_reason: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    line_item: Mapped["LineItem"] = relationship(back_populates="pga_flags")


class ADCVDFlag(Base):
    """Suggested AD/CVD exposure tied to a specific order/scope reference."""
    __tablename__ = "adcvd_flags"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    line_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("line_items.id"), nullable=False, index=True)

    case_number: Mapped[str] = mapped_column(String(32))  # e.g. "A-570-984"
    order_title: Mapped[str] = mapped_column(String(255))
    scope_citation: Mapped[str] = mapped_column(Text)  # exact scope language matched
    adcvd_order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("adcvd_orders.id"))
    confidence: Mapped[float] = mapped_column()

    acknowledged: Mapped[bool] = mapped_column(default=False)
    acknowledged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    override_reason: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    line_item: Mapped["LineItem"] = relationship(back_populates="adcvd_flags")
