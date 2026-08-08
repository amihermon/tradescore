"""Read-only, per-shipment-gated client view: the natural-language
translation layer. CLIENT_READONLY users are scoped both by tenant_id (ORM
level, see auth/security.py) and by client_scope (their own importer name)
so they only ever see their own shipments."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import CurrentUser, get_current_user, get_tenant_db, require_role
from app.models.shipment import ShipmentEntry
from app.models.tenant import UserRole
from app.schemas.shipment import ShipmentQueueRow

router = APIRouter(prefix="/client-portal", tags=["client-portal"])


@router.get("/shipments", response_model=list[ShipmentQueueRow])
def my_shipments(
    user: CurrentUser = Depends(require_role(UserRole.CLIENT_READONLY)),
    db: Session = Depends(get_tenant_db),
):
    if not user.client_scope:
        # Fail closed: a client account with no configured scope sees
        # nothing, rather than accidentally matching every shipment whose
        # importer_of_record happens to be null (e.g. pre-extraction).
        return []
    stmt = select(ShipmentEntry).where(ShipmentEntry.importer_of_record == user.client_scope)
    rows = db.execute(stmt).scalars().all()
    return [
        ShipmentQueueRow(
            id=r.id, importer_of_record=r.importer_of_record, total_value=r.total_value,
            review_status=r.review_status, risk_rating=r.risk_rating,
            line_item_count=len(r.line_items), created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/shipments/{shipment_id}/summary")
def plain_language_summary(
    shipment_id: uuid.UUID,
    user: CurrentUser = Depends(require_role(UserRole.CLIENT_READONLY)),
    db: Session = Depends(get_tenant_db),
):
    """Client-safe translation: no internal HTS-suggestion internals,
    confidence scores, or override reasoning — just the shipment's current
    status and risk rating in plain language. Gated per-shipment: 404s if
    the shipment doesn't belong to this client, even within the tenant."""
    shipment = db.get(ShipmentEntry, shipment_id)
    if (
        shipment is None
        or not user.client_scope
        or shipment.importer_of_record is None
        or shipment.importer_of_record != user.client_scope
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shipment not found")

    status_copy = {
        "new": "Your shipment documents have been received and are queued for processing.",
        "extracted": "Your shipment details have been extracted and are being reviewed.",
        "ai_classified": "Tariff classifications have been suggested and are pending broker review.",
        "pga_flagged": "Additional agency requirements were identified and are pending broker review.",
        "pending_broker_review": "Your licensed customs broker is reviewing this shipment.",
        "approved": "Your broker has approved this shipment for filing.",
        "exported_to_filing_platform": "Your shipment has been sent to your broker's filing system.",
    }
    return {
        "shipment_id": str(shipment.id),
        "status_message": status_copy.get(shipment.review_status.value, shipment.review_status.value),
        "risk_rating": shipment.risk_rating.value if shipment.risk_rating else None,
        "risk_explanation": shipment.risk_explanation,
        "note": "All classifications and flags shown to your broker are suggestions pending their review; nothing here has been filed with customs authorities without your broker's approval.",
    }
