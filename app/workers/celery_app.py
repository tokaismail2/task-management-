"""Celery application instance and configuration."""
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "task_management_api",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.email_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=60,
    task_soft_time_limit=45,
    worker_max_tasks_per_child=200,
    broker_connection_retry_on_startup=True,
    task_default_retry_delay=10,
)
