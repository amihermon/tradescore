"""Manual portal intake. Writes raw_intake first, unmodified, then enqueues
the same downstream Celery pipeline the email listener uses (see
app/ingestion/tasks.py) — one processing path regardless of entry point."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.security import CurrentUser, get_tenant_db, require_role
from app.ingestion.tasks import process_raw_intake
from app.models.intake import IntakeSource, RawIntake
from app.models.tenant import UserRole
from app.schemas.intake import PortalIntakeRequest

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


@router.post("/portal")
def submit_portal_intake(
    body: PortalIntakeRequest,
    user: CurrentUser = Depends(require_role(UserRole.BROKER, UserRole.ADMIN, UserRole.ANALYST)),
    db: Session = Depends(get_tenant_db),
):
    intake = RawIntake(
        tenant_id=user.tenant_id,
        source=IntakeSource.PORTAL,
        sender=str(user.id),
        raw_text=body.text,
        attachment_names=[body.attachment_note] if body.attachment_note else [],
    )
    db.add(intake)
    db.commit()
    db.refresh(intake)

    process_raw_intake.delay(str(intake.id))
    return {"raw_intake_id": str(intake.id), "status": "queued"}
