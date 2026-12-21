from celery import Celery

from app.core.config import get_settings

settings = get_settings()
broker_url = settings.celery_broker_url or settings.redis_url.rsplit("/", 1)[0] + "/1"

celery_app = Celery("seatsync", broker=broker_url, include=["app.worker.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "dispatch-outbox": {"task": "outbox.dispatch", "schedule": 5.0},
        "redrive-webhooks": {"task": "webhooks.redrive", "schedule": 15.0},
        "expire-holds": {"task": "holds.expire_stale", "schedule": 60.0},
    },
)
