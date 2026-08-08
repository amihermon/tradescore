"""IMAP polling of a designated intake inbox. Each unseen message becomes a
raw_intake row (body text + attachment metadata) before anything else
happens — attachments are parsed/OCR'd into extracted_attachment_text but
the original bytes go to S3 untouched and raw_text is never edited.

Graph API (Microsoft 365) polling would follow the same shape; add a
graph_listener.py implementing the same "poll -> raw_intake row -> enqueue
process_raw_intake" contract if the buyer's mailbox is O365 instead of IMAP.
"""
import email
import imaplib
from email.header import decode_header

from app.celery_app import celery_app
from app.config import get_settings
from app.db import SessionLocal
from app.ingestion.pdf_extract import extract_image_text, extract_pdf_text
from app.ingestion.storage import put_document
from app.ingestion.tasks import process_raw_intake
from app.models.intake import IntakeSource, RawIntake
from app.models.tenant import Tenant

settings = get_settings()


def _decode(value) -> str:
    if value is None:
        return ""
    parts = decode_header(value)
    return "".join(
        p.decode(enc or "utf-8", errors="replace") if isinstance(p, bytes) else p
        for p, enc in parts
    )


@celery_app.task(name="app.ingestion.email_listener.poll_inbox")
def poll_inbox():
    """Scheduled via celery beat (see celery_app.py). No-ops with a clear log
    line if the mailbox isn't configured, rather than failing the beat run."""
    if not (settings.INTAKE_IMAP_HOST and settings.INTAKE_IMAP_USER and settings.INTAKE_IMAP_PASSWORD):
        return {"skipped": True, "reason": "INTAKE_IMAP_* not configured"}

    db = SessionLocal()
    processed = 0
    try:
        # Single-tenant mailbox assumption: each brokerage tenant runs its own
        # dedicated intake inbox. Multi-mailbox polling for many tenants from
        # one worker would iterate a per-tenant credential table instead.
        tenant = db.query(Tenant).first()
        if tenant is None:
            return {"skipped": True, "reason": "no tenant provisioned yet"}

        conn = imaplib.IMAP4_SSL(settings.INTAKE_IMAP_HOST)
        conn.login(settings.INTAKE_IMAP_USER, settings.INTAKE_IMAP_PASSWORD)
        conn.select(settings.INTAKE_IMAP_FOLDER)
        _, msg_ids = conn.search(None, "UNSEEN")

        for msg_id in msg_ids[0].split():
            _, msg_data = conn.fetch(msg_id, "(RFC822)")
            raw_email = msg_data[0][1]
            message = email.message_from_bytes(raw_email)

            body_text = ""
            attachment_names, attachment_keys, extracted_text = [], [], {}

            for part in message.walk():
                content_type = part.get_content_type()
                disposition = str(part.get("Content-Disposition") or "")

                if content_type == "text/plain" and "attachment" not in disposition:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body_text += payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                    continue

                if "attachment" in disposition or content_type in ("application/pdf", "image/jpeg", "image/png"):
                    filename = _decode(part.get_filename()) or f"attachment_{len(attachment_names)}"
                    payload = part.get_payload(decode=True)
                    if not payload:
                        continue
                    attachment_names.append(filename)
                    key = put_document(str(tenant.id), filename, payload)
                    attachment_keys.append(key)

                    if content_type == "application/pdf":
                        extracted_text[filename] = extract_pdf_text(payload)
                    elif content_type.startswith("image/"):
                        extracted_text[filename] = extract_image_text(payload)

            intake = RawIntake(
                tenant_id=tenant.id,
                source=IntakeSource.EMAIL,
                sender=_decode(message.get("From")),
                raw_text=body_text,
                attachment_names=attachment_names,
                attachment_s3_keys=attachment_keys,
                extracted_attachment_text=extracted_text,
            )
            db.add(intake)
            db.commit()
            db.refresh(intake)

            process_raw_intake.delay(str(intake.id))
            conn.store(msg_id, "+FLAGS", "\\Seen")
            processed += 1

        conn.close()
        conn.logout()
    finally:
        db.close()

    return {"processed": processed}
