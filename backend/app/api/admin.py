"""Admin surface: PGA trigger table maintenance (this is a living dataset,
not a one-time load — see reference.py docstring) plus tenant user
management."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import CurrentUser, get_tenant_db, require_role
from app.models.reference import PGATrigger
from app.models.tenant import UserRole

router = APIRouter(prefix="/admin", tags=["admin"])


class PGATriggerIn(BaseModel):
    agency: str
    keyword_pattern: str
    hts_prefix: str | None = None
    requirement: str
    requirement_detail: str
    source_url: str | None = None
    is_active: bool = True


class PGATriggerOut(PGATriggerIn):
    id: uuid.UUID

    model_config = {"from_attributes": True}


@router.get("/pga-triggers", response_model=list[PGATriggerOut])
def list_pga_triggers(user: CurrentUser = Depends(require_role(UserRole.ADMIN)), db: Session = Depends(get_tenant_db)):
    return db.execute(select(PGATrigger).order_by(PGATrigger.agency)).scalars().all()


@router.post("/pga-triggers", response_model=PGATriggerOut)
def create_pga_trigger(body: PGATriggerIn, user: CurrentUser = Depends(require_role(UserRole.ADMIN)), db: Session = Depends(get_tenant_db)):
    trigger = PGATrigger(**body.model_dump(), created_by_user_id=user.id)
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger


@router.put("/pga-triggers/{trigger_id}", response_model=PGATriggerOut)
def update_pga_trigger(trigger_id: uuid.UUID, body: PGATriggerIn, user: CurrentUser = Depends(require_role(UserRole.ADMIN)), db: Session = Depends(get_tenant_db)):
    trigger = db.get(PGATrigger, trigger_id)
    if trigger is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PGA trigger not found")
    for k, v in body.model_dump().items():
        setattr(trigger, k, v)
    db.commit()
    db.refresh(trigger)
    return trigger


@router.delete("/pga-triggers/{trigger_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_pga_trigger(trigger_id: uuid.UUID, user: CurrentUser = Depends(require_role(UserRole.ADMIN)), db: Session = Depends(get_tenant_db)):
    """Soft-delete (deactivate) rather than hard-delete: prior AI suggestions
    may still reference this trigger_id for audit purposes."""
    trigger = db.get(PGATrigger, trigger_id)
    if trigger is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PGA trigger not found")
    trigger.is_active = False
    db.commit()
