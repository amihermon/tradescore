"""Celery orchestration for the AI core: extraction -> per-line-item RAG
classification -> risk rollup -> status transition to PENDING_BROKER_REVIEW.
Every step here only ever produces suggestions; the pipeline never sets
review_status to APPROVED or EXPORTED_TO_FILING_PLATFORM — those transitions
happen exclusively in app/api/shipments.py and app/api/integration.py behind
a recorded human action.
"""
from app.ai.classification import classify_line_item, persist_classification
from app.ai.extraction import extract_shipment_data
from app.ai.risk import compute_risk
from app.celery_app import celery_app
from app.db import SessionLocal
from app.models.intake import RawIntake
from app.models.shipment import LineItem, ReviewStatus, ShipmentEntry


@celery_app.task(name="app.ai.tasks.run_extraction_and_classification")
def run_extraction_and_classification(shipment_id: str):
    db = SessionLocal()
    try:
        shipment = db.get(ShipmentEntry, shipment_id)
        if shipment is None:
            return {"skipped": True}

        intake = db.get(RawIntake, shipment.raw_intake_id) if shipment.raw_intake_id else None
        document_text = _combined_text(intake) if intake else ""

        extracted = extract_shipment_data(document_text, db, shipment.tenant_id, shipment.id)

        shipment.importer_of_record = extracted.get("importer_of_record")
        shipment.seller = extracted.get("seller")
        shipment.buyer = extracted.get("buyer")
        shipment.incoterms = extracted.get("incoterms")
        shipment.total_value = extracted.get("total_value")
        shipment.currency = extracted.get("currency") or "USD"
        shipment.review_status = ReviewStatus.EXTRACTED

        for i, li in enumerate(extracted.get("line_items", []), start=1):
            db.add(LineItem(
                tenant_id=shipment.tenant_id, shipment_id=shipment.id, line_number=i,
                description=li["description"], quantity=li.get("quantity"),
                unit_of_measure=li.get("unit_of_measure"), unit_price=li.get("unit_price"),
                country_of_origin=li.get("country_of_origin"),
            ))
        db.commit()
        db.refresh(shipment)

        any_pga, any_adcvd = False, False
        for li in shipment.line_items:
            result = classify_line_item(db, li, shipment.tenant_id)
            persist_classification(db, li, shipment.tenant_id, result)
            any_pga = any_pga or bool(result["pga_flags"])
            any_adcvd = any_adcvd or bool(result["adcvd_flags"])
        db.commit()
        db.refresh(shipment)

        rating, explanation = compute_risk(shipment)
        shipment.risk_rating = rating
        shipment.risk_explanation = explanation
        shipment.review_status = (
            ReviewStatus.PGA_FLAGGED if any_pga else
            ReviewStatus.AI_CLASSIFIED if shipment.line_items else
            ReviewStatus.EXTRACTED
        )
        # Regardless of sub-status, nothing is ready to file until a broker
        # looks at it — reflect that in the queue immediately.
        shipment.review_status = ReviewStatus.PENDING_BROKER_REVIEW
        db.commit()
    finally:
        db.close()

    return {"shipment_id": shipment_id}


@celery_app.task(name="app.ai.tasks.refresh_hts_reference_data")
def refresh_hts_reference_data():
    """Scheduled daily (see celery_app.py beat schedule). Delegates to
    scripts/ingest_hts.py's logic; kept as a thin wrapper so the same code
    path can be run standalone via `python3 scripts/ingest_hts.py` for
    manual/backfill runs."""
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parent.parent.parent.parent / "scripts" / "ingest_hts.py"
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=1800)
    return {"returncode": result.returncode, "stdout": result.stdout[-2000:], "stderr": result.stderr[-2000:]}


def _combined_text(intake: RawIntake) -> str:
    parts = [intake.raw_text or ""]
    for filename, text in (intake.extracted_attachment_text or {}).items():
        parts.append(f"--- {filename} ---\n{text}")
    return "\n\n".join(p for p in parts if p)
