from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "streamforge",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.tasks.transcode",
        "app.tasks.view_counter"
    ]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

# Celery Beat schedule
celery_app.conf.beat_schedule = {
    "flush-redis-views-to-db": {
        "task": "app.tasks.view_counter.flush_views_task",
        "schedule": 60.0, # Run every minute
    }
}
