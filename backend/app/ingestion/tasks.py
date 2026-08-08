"""Shared downstream pipeline for both intake paths (email + manual portal):
mark shipment as extracted, then hand off to the AI extraction/classification
core. One pipeline regardless of entry point, per spec."""
from app.celery_app import celery_app
from app.db import SessionLocal
from app.models.intake import RawIntake
from app.models.shipment import ReviewStatus, ShipmentEntry


@celery_app.task(name="app.ingestion.tasks.process_raw_intake")
def process_raw_intake(raw_intake_id: str):
    from app.ai.tasks import run_extraction_and_classification  # avoid circular import at module load

    db = SessionLocal()
    try:
        intake = db.get(RawIntake, raw_intake_id)
        if intake is None or intake.processed:
            return {"skipped": True}

        shipment = ShipmentEntry(
            tenant_id=intake.tenant_id,
            raw_intake_id=intake.id,
            review_status=ReviewStatus.NEW,
        )
        db.add(shipment)
        db.commit()
        db.refresh(shipment)

        shipment_id = str(shipment.id)

        intake.processed = True
        intake.shipment_entry_id = shipment.id
        db.commit()
    finally:
        db.close()

    run_extraction_and_classification.delay(shipment_id)
    return {"shipment_id": shipment_id}
