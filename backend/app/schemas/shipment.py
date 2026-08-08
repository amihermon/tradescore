"""Pydantic API contracts. Copy referencing 'suggested'/'flagged'/'pending
review' is deliberate — never 'determined' or 'confirmed' anywhere a
classification, PGA flag, or AD/CVD flag is described, per the platform's
core compliance framing."""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.shipment import ReviewStatus, RiskRating


class HTSSuggestionOut(BaseModel):
    id: uuid.UUID
    rank: int
    hts_code: str
    confidence: float = Field(description="Model confidence 0-1. Not a legal determination.")
    rationale: str
    citation_source_type: str
    citation_source_id: str
    citation_excerpt: str

    model_config = {"from_attributes": True}


class PGAFlagOut(BaseModel):
    id: uuid.UUID
    agency: str
    requirement: str
    triggering_language: str = Field(description="Excerpt from the line item description that triggered this suggested flag")
    acknowledged: bool
    override_reason: str | None

    model_config = {"from_attributes": True}


class ADCVDFlagOut(BaseModel):
    id: uuid.UUID
    case_number: str
    order_title: str
    scope_citation: str
    confidence: float
    acknowledged: bool
    override_reason: str | None

    model_config = {"from_attributes": True}


class LineItemOut(BaseModel):
    id: uuid.UUID
    line_number: int
    description: str
    quantity: float | None
    unit_of_measure: str | None
    unit_price: float | None
    country_of_origin: str | None
    approved: bool
    override_reason: str | None
    final_hts_code: str | None
    hts_suggestions: list[HTSSuggestionOut] = []
    pga_flags: list[PGAFlagOut] = []
    adcvd_flags: list[ADCVDFlagOut] = []

    model_config = {"from_attributes": True}


class ShipmentEntryOut(BaseModel):
    id: uuid.UUID
    importer_of_record: str | None
    seller: str | None
    buyer: str | None
    incoterms: str | None
    total_value: float | None
    currency: str
    review_status: ReviewStatus
    risk_rating: RiskRating | None
    risk_explanation: str | None
    created_at: datetime
    line_items: list[LineItemOut] = []

    model_config = {"from_attributes": True}


class ShipmentQueueRow(BaseModel):
    """Lighter-weight row for the queue view."""
    id: uuid.UUID
    importer_of_record: str | None
    total_value: float | None
    review_status: ReviewStatus
    risk_rating: RiskRating | None
    line_item_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class LineItemApproveRequest(BaseModel):
    approved: bool
    final_hts_code: str | None = None
    override_reason: str | None = Field(
        None, description="Required whenever the broker rejects every AI suggestion or changes the code"
    )


class FlagAcknowledgeRequest(BaseModel):
    acknowledged: bool
    override_reason: str | None = None
