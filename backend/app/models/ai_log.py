"""Every Claude API call and its full input/output, for audit and for
debugging misclassifications. Never truncated or summarized on write."""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class AICallLog(Base):
    __tablename__ = "ai_call_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    line_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("line_items.id"), index=True)

    call_type: Mapped[str] = mapped_column(String(32))  # "extraction" | "hts_classification" | "pga_screen" | "adcvd_screen"
    model: Mapped[str] = mapped_column(String(64))

    retrieved_context: Mapped[dict] = mapped_column(JSON)   # what RAG passages were fed in
    request_payload: Mapped[dict] = mapped_column(JSON)     # full messages/tools sent to Claude
    response_payload: Mapped[dict] = mapped_column(JSON)    # full raw response

    passed_citation_check: Mapped[bool] = mapped_column(default=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(512))  # populated when output was rejected for lacking a citation

    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
