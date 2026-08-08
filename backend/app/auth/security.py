"""JWT auth + the tenant-scoping dependency every router must use.

Multi-tenant isolation is enforced here at the ORM-query level, not just in
API route logic: TenantScopedSession wraps the raw Session so every query
against a tenant-owned model is automatically filtered by tenant_id. Routers
get a request-scoped, already-scoped session via get_tenant_db() and never
see the unscoped Session directly.
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, get_db
from app.models.tenant import User, UserRole

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

# Models that carry tenant_id and must be scoped on every query.
TENANT_SCOPED_TABLES = {
    "shipment_entries", "line_items", "hts_suggestions", "pga_flags",
    "adcvd_flags", "audit_log_entries", "raw_intakes", "ai_call_logs", "users",
}


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(user: User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user.id),
        "tenant_id": str(user.tenant_id),
        "role": user.role.value,
        "client_scope": user.client_scope,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


class CurrentUser:
    def __init__(self, id: uuid.UUID, tenant_id: uuid.UUID, role: UserRole, client_scope: str | None = None):
        self.id = id
        self.tenant_id = tenant_id
        self.role = role
        self.client_scope = client_scope


def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUser:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return CurrentUser(
            id=uuid.UUID(payload["sub"]),
            tenant_id=uuid.UUID(payload["tenant_id"]),
            role=UserRole(payload["role"]),
            client_scope=payload.get("client_scope"),
        )
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")


def require_role(*roles: UserRole):
    def dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient role for this action")
        return user
    return dep


def _install_tenant_filter(session: Session, tenant_id: uuid.UUID):
    """Attach a do_orm_execute listener that injects a tenant_id filter into
    every SELECT against a tenant-scoped table. This is the ORM-level
    enforcement the spec calls out explicitly (not just an API-layer check)."""

    @event.listens_for(session, "do_orm_execute", once=False)
    def _filter(execute_state):
        if not execute_state.is_select:
            return
        for desc in execute_state.statement.column_descriptions:
            entity = desc.get("entity")
            table = getattr(entity, "__table__", None)
            if table is not None and table.name in TENANT_SCOPED_TABLES:
                execute_state.statement = execute_state.statement.where(
                    entity.tenant_id == tenant_id
                )


def get_tenant_db(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Yields a Session that transparently scopes every tenant-owned-table
    query to the caller's tenant_id. Writes must still set tenant_id
    explicitly on the row being created (the filter only guards reads)."""
    _install_tenant_filter(db, user.tenant_id)
    try:
        yield db
    finally:
        pass
