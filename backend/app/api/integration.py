"""Export endpoints: the only path by which data leaves this platform
toward a broker's filing system. Gated on every line item already carrying
a recorded human approval — there is no route here that exports an
unapproved shipment, and no route anywhere in this codebase that reaches
CBP's ABI/ACE system directly (see app/integration/adapters/base.py
EntryFilingAdapter for why)."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth.security import CurrentUser, get_tenant_db, require_role
from app.integration.adapters import get_adapter
from app.integration.audit import record_export
from app.models.shipment import ReviewStatus, ShipmentEntry
from app.models.tenant import UserRole

router = APIRouter(prefix="/integration", tags=["integration"])


@router.post("/shipments/{shipment_id}/export")
def export_shipment(
    shipment_id: uuid.UUID,
    platform: str,
    webhook_url: str | None = None,
    user: CurrentUser = Depends(require_role(UserRole.BROKER, UserRole.ADMIN)),
    db: Session = Depends(get_tenant_db),
):
    shipment = db.get(ShipmentEntry, shipment_id)
    if shipment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shipment not found")
    if shipment.review_status != ReviewStatus.APPROVED:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Shipment is '{shipment.review_status.value}', not approved. "
            "Every line item must be broker-approved before export.",
        )

    adapter = get_adapter(platform, webhook_url=webhook_url)
    result = adapter.export(shipment)

    record_export(
        db, tenant_id=user.tenant_id, user_id=user.id, shipment_id=shipment.id,
        destination_platform=result.destination_platform, payload=result.payload,
    )

    if result.delivered:
        shipment.review_status = ReviewStatus.EXPORTED_TO_FILING_PLATFORM
        shipment.updated_at = datetime.now(timezone.utc)
    db.commit()

    if result.file_bytes is not None:
        media_type = "text/csv" if result.file_name.endswith(".csv") else \
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return Response(
            content=result.file_bytes, media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{result.file_name}"'},
        )
    return {"delivered": result.delivered, "destination_platform": result.destination_platform, "detail": result.detail}
