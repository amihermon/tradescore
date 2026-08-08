from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "tradescore",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.ingestion.tasks",
        "app.ingestion.email_listener",
        "app.ai.tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)

celery_app.conf.beat_schedule = {
    "poll-intake-inbox": {
        "task": "app.ingestion.email_listener.poll_inbox",
        "schedule": 120.0,  # every 2 minutes; adjust per mailbox volume
    },
    "refresh-hts-reference-data": {
        "task": "app.ai.tasks.refresh_hts_reference_data",
        "schedule": crontab(hour=3, minute=0),  # daily; USITC revisions are infrequent but this catches them promptly
    },
}
