"""Searchable audit/history view. Sellable on its own per spec — brokers can
export this as evidence of reasonable care."""
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import CurrentUser, get_current_user, get_tenant_db
from app.models.audit import AuditLogEntry

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditLogEntryOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: str
    payload: dict
    reason: str | None
    destination_platform: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


@router.get("", response_model=list[AuditLogEntryOut])
def search_audit_log(
    entity_type: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 500,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_tenant_db),
):
    stmt = select(AuditLogEntry).order_by(AuditLogEntry.created_at.desc()).limit(min(limit, 2000))
    if entity_type:
        stmt = stmt.where(AuditLogEntry.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditLogEntry.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLogEntry.action == action)
    if since:
        stmt = stmt.where(AuditLogEntry.created_at >= since)
    if until:
        stmt = stmt.where(AuditLogEntry.created_at <= until)
    return db.execute(stmt).scalars().all()


@router.get("/export.csv")
def export_audit_log_csv(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_tenant_db)):
    rows = db.execute(select(AuditLogEntry).order_by(AuditLogEntry.created_at.desc()).limit(5000)).scalars().all()
    lines = ["timestamp,user_id,action,entity_type,entity_id,reason,destination_platform"]
    for r in rows:
        reason = (r.reason or "").replace(",", ";").replace("\n", " ")
        lines.append(f"{r.created_at.isoformat()},{r.user_id},{r.action},{r.entity_type},{r.entity_id},{reason},{r.destination_platform or ''}")
    return Response("\n".join(lines), media_type="text/csv",
                     headers={"Content-Disposition": 'attachment; filename="audit_log.csv"'})
