"""Dev/bootstrap DB setup: enables pgvector, creates all tables, and seeds
one demo tenant + admin user. For production, use Alembic migrations
instead of create_all (this script is intentionally simple for local/dev
bring-up, not a migration tool).

    python3 scripts/init_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import text

from app import models  # noqa: F401 - registers all models on Base
from app.auth.security import hash_password
from app.db import Base, SessionLocal, engine
from app.models.tenant import Tenant, User, UserRole

if __name__ == "__main__":
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    print("tables created, pgvector extension enabled")

    db = SessionLocal()
    try:
        if not db.query(Tenant).first():
            tenant = Tenant(name="Demo Brokerage LLC", broker_license_number="12345")
            db.add(tenant)
            db.flush()
            admin = User(
                tenant_id=tenant.id, email="admin@demo-brokerage.example",
                hashed_password=hash_password("changeme"), full_name="Demo Admin",
                role=UserRole.ADMIN,
            )
            db.add(admin)
            db.commit()
            print("seeded demo tenant 'Demo Brokerage LLC' and admin@demo-brokerage.example / changeme")
        else:
            print("tenant already exists, skipped seeding")
    finally:
        db.close()
