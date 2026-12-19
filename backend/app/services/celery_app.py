"""Optional Celery application for background task execution when Redis is configured."""
from app.core.config import settings

try:
    from celery import Celery

    celery_app = Celery(
        "jobpilot_ai",
        broker=settings.REDIS_URL,
        backend=settings.REDIS_URL,
    )
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
    )
except Exception:
    celery_app = None
