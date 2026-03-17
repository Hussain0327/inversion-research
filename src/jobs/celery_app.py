from celery import Celery

from src.config import settings

celery_app = Celery(
    "inversion_engine",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "src.jobs.parse_tasks.*": {"queue": "parsing"},
        "src.jobs.extraction_tasks.*": {"queue": "extraction"},
        "src.jobs.engine_tasks.*": {"queue": "default"},
    },
    task_default_queue="default",
)

celery_app.autodiscover_tasks(["src.jobs"])
