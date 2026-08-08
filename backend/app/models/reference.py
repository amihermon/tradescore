"""Grounding data for the RAG layer: HTS legal text, AD/CVD scope language,
CBP CROSS rulings, and PGA trigger rules. These are shared/global tables
(not tenant-scoped) since tariff law is the same for every brokerage tenant.

Embeddings use pgvector. Actual ingestion happens via the provider classes
in app/ai/rag/ — this file only defines storage shape. See
app/ai/rag/interfaces.py for the swappable-source design and the top-level
README for what's required to move each of these from sample to live data.
"""
import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Float, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

EMBEDDING_DIM = 1024  # voyage-3 output dimension; keep in sync with app/ai/rag/embeddings.py's model choice


class HTSReference(Base):
    """One HTS heading/subheading: legal text + GRI notes + chapter/section
    notes, as published by USITC. `source_revision` is the USITC schedule
    revision tag this row was pulled from, so a diff job can detect changes."""
    __tablename__ = "hts_references"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hts_code: Mapped[str] = mapped_column(String(32), index=True)
    indent: Mapped[int] = mapped_column(default=0)
    description: Mapped[str] = mapped_column(Text)
    # Duty-rate text is free-form and can be a long compound/conditional
    # clause (e.g. "$1.90/kg + 3.9%, except ..."), not a short code — Text,
    # not VARCHAR, to avoid guessing a length limit against USITC's data.
    general_rate: Mapped[str | None] = mapped_column(Text)
    special_rate: Mapped[str | None] = mapped_column(Text)
    column2_rate: Mapped[str | None] = mapped_column(Text)
    unit_of_quantity: Mapped[str | None] = mapped_column(String(255))
    chapter_notes: Mapped[str | None] = mapped_column(Text)
    gri_notes: Mapped[str | None] = mapped_column(Text)

    source_revision: Mapped[str] = mapped_column(String(64))  # e.g. "2026 Revision 3"
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)


class ADCVDOrder(Base):
    """Active AD/CVD order scope language from Commerce/ITA + Federal
    Register. last_verified_at is surfaced in the UI per spec so a broker
    can see if the underlying order data might be stale."""
    __tablename__ = "adcvd_orders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_number: Mapped[str] = mapped_column(String(32), index=True)  # e.g. "A-570-984" / "C-570-985"
    order_title: Mapped[str] = mapped_column(String(255))
    country: Mapped[str] = mapped_column(String(2))
    scope_text: Mapped[str] = mapped_column(Text)
    exclusions_text: Mapped[str | None] = mapped_column(Text)
    hts_codes_referenced: Mapped[str | None] = mapped_column(String(512))  # comma-separated, informational only per spec (not a coarse heuristic match)
    federal_register_citation: Mapped[str | None] = mapped_column(String(128))
    effective_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)


class CROSSRuling(Base):
    """CBP CROSS binding ruling: prior classification decisions on similar
    products, one of the strongest pieces of classification evidence."""
    __tablename__ = "cross_rulings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ruling_number: Mapped[str] = mapped_column(String(32), index=True)  # e.g. "NY N123456"
    ruling_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hts_code: Mapped[str] = mapped_column(String(16), index=True)
    product_description: Mapped[str] = mapped_column(Text)
    ruling_text: Mapped[str] = mapped_column(Text)

    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)


class PGATrigger(Base):
    """Structured, admin-maintained table mapping product keyword/category
    patterns to a specific PGA and the specific requirement triggered. This
    is intentionally NOT free-text AI inference — see app/api/admin.py for
    the CRUD interface brokers use to keep this current."""
    __tablename__ = "pga_triggers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agency: Mapped[str] = mapped_column(String(16), index=True)  # FDA, USDA_APHIS, CPSC, EPA, FCC, ...
    keyword_pattern: Mapped[str] = mapped_column(String(255))  # simple substring/regex pattern matched against line-item descriptions
    hts_prefix: Mapped[str | None] = mapped_column(String(16))  # optional additional match on HTS chapter/heading
    requirement: Mapped[str] = mapped_column(String(255))  # e.g. "FDA cosmetics facility registration + prior notice"
    requirement_detail: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(512))

    is_active: Mapped[bool] = mapped_column(default=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
