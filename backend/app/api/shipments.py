"""Queue view, shipment detail, and the per-line-item approve/override
control the spec requires as a mandatory gate on every classification, PGA
flag, and AD/CVD flag. Overrides always capture a reason and always write
to the audit log — that's not optional here."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import CurrentUser, get_current_user, get_tenant_db, require_role
from app.models.audit import AuditLogEntry
from app.models.shipment import LineItem, PGAFlag, ADCVDFlag, ReviewStatus, ShipmentEntry
from app.models.tenant import UserRole
from app.schemas.shipment import (
    FlagAcknowledgeRequest, LineItemApproveRequest, ShipmentEntryOut, ShipmentQueueRow,
)

router = APIRouter(prefix="/shipments", tags=["shipments"])


@router.get("", response_model=list[ShipmentQueueRow])
def queue(
    status_filter: ReviewStatus | None = None,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_tenant_db),
):
    stmt = select(ShipmentEntry).order_by(ShipmentEntry.created_at.desc())
    if status_filter:
        stmt = stmt.where(ShipmentEntry.review_status == status_filter)
    rows = db.execute(stmt).scalars().all()
    return [
        ShipmentQueueRow(
            id=r.id, importer_of_record=r.importer_of_record, total_value=r.total_value,
            review_status=r.review_status, risk_rating=r.risk_rating,
            line_item_count=len(r.line_items), created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/{shipment_id}", response_model=ShipmentEntryOut)
def detail(shipment_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_tenant_db)):
    shipment = db.get(ShipmentEntry, shipment_id)
    if shipment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shipment not found")
    return shipment


@router.post("/{shipment_id}/line-items/{line_item_id}/approve", response_model=ShipmentEntryOut)
def approve_line_item(
    shipment_id: uuid.UUID,
    line_item_id: uuid.UUID,
    body: LineItemApproveRequest,
    user: CurrentUser = Depends(require_role(UserRole.BROKER, UserRole.ADMIN)),
    db: Session = Depends(get_tenant_db),
):
    """The mandatory per-line-item sign-off. Rejecting every AI suggestion
    (approved=True with a final_hts_code that doesn't match a suggestion, or
    approved=False) requires override_reason — enforced here, not just in
    the UI, since this is the compliance-critical gate."""
    li = db.get(LineItem, line_item_id)
    if li is None or li.shipment_id != shipment_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Line item not found")

    suggested_codes = {s.hts_code for s in li.hts_suggestions}
    is_override = body.final_hts_code is not None and body.final_hts_code not in suggested_codes
    if (not body.approved or is_override) and not body.override_reason:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "override_reason is required when rejecting or changing a suggested classification")

    before = {"approved": li.approved, "final_hts_code": li.final_hts_code, "override_reason": li.override_reason}

    li.approved = body.approved
    li.final_hts_code = body.final_hts_code
    li.override_reason = body.override_reason
    li.approved_by_user_id = user.id
    li.approved_at = datetime.now(timezone.utc)

    db.add(AuditLogEntry(
        tenant_id=user.tenant_id, user_id=user.id,
        action="line_item.override" if is_override or not body.approved else "line_item.approve",
        entity_type="line_item", entity_id=str(li.id),
        payload={"before": before, "after": {"approved": li.approved, "final_hts_code": li.final_hts_code}},
        reason=body.override_reason,
    ))

    shipment = db.get(ShipmentEntry, shipment_id)
    if all(item.approved for item in shipment.line_items):
        shipment.review_status = ReviewStatus.APPROVED
        shipment.approved_by_user_id = user.id
        shipment.approved_at = datetime.now(timezone.utc)
    else:
        shipment.review_status = ReviewStatus.PENDING_BROKER_REVIEW

    db.commit()
    db.refresh(shipment)
    return shipment


@router.post("/{shipment_id}/pga-flags/{flag_id}/acknowledge", response_model=ShipmentEntryOut)
def acknowledge_pga_flag(
    shipment_id: uuid.UUID,
    flag_id: uuid.UUID,
    body: FlagAcknowledgeRequest,
    user: CurrentUser = Depends(require_role(UserRole.BROKER, UserRole.ADMIN)),
    db: Session = Depends(get_tenant_db),
):
    flag = db.get(PGAFlag, flag_id)
    if flag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PGA flag not found")
    if not body.acknowledged and not body.override_reason:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "override_reason is required to dismiss a PGA flag")

    flag.acknowledged = body.acknowledged
    flag.acknowledged_by_user_id = user.id
    flag.acknowledged_at = datetime.now(timezone.utc)
    flag.override_reason = body.override_reason

    db.add(AuditLogEntry(
        tenant_id=user.tenant_id, user_id=user.id,
        action="pga_flag.acknowledge" if body.acknowledged else "pga_flag.override",
        entity_type="pga_flag", entity_id=str(flag.id),
        payload={"agency": flag.agency, "requirement": flag.requirement, "acknowledged": body.acknowledged},
        reason=body.override_reason,
    ))
    db.commit()
    shipment = db.get(ShipmentEntry, shipment_id)
    db.refresh(shipment)
    return shipment


@router.post("/{shipment_id}/adcvd-flags/{flag_id}/acknowledge", response_model=ShipmentEntryOut)
def acknowledge_adcvd_flag(
    shipment_id: uuid.UUID,
    flag_id: uuid.UUID,
    body: FlagAcknowledgeRequest,
    user: CurrentUser = Depends(require_role(UserRole.BROKER, UserRole.ADMIN)),
    db: Session = Depends(get_tenant_db),
):
    flag = db.get(ADCVDFlag, flag_id)
    if flag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AD/CVD flag not found")
    if not body.acknowledged and not body.override_reason:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "override_reason is required to dismiss an AD/CVD flag")

    flag.acknowledged = body.acknowledged
    flag.acknowledged_by_user_id = user.id
    flag.acknowledged_at = datetime.now(timezone.utc)
    flag.override_reason = body.override_reason

    db.add(AuditLogEntry(
        tenant_id=user.tenant_id, user_id=user.id,
        action="adcvd_flag.acknowledge" if body.acknowledged else "adcvd_flag.override",
        entity_type="adcvd_flag", entity_id=str(flag.id),
        payload={"case_number": flag.case_number, "acknowledged": body.acknowledged},
        reason=body.override_reason,
    ))
    db.commit()
    shipment = db.get(ShipmentEntry, shipment_id)
    db.refresh(shipment)
    return shipment
