"""Celery application configuration and task discovery."""

from types import SimpleNamespace

try:
    from celery import Celery
    from celery.signals import task_failure
    from kombu import Exchange, Queue
except ModuleNotFoundError:
    class _Signal:
        def connect(self, func=None, **kwargs):
            if func is None:
                def decorator(inner):
                    return inner

                return decorator
            return func

    class Exchange:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs

    class Queue:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs

    class _TaskWrapper:
        def __init__(self, func, *, bind: bool, max_retries: int, name: str | None):
            self._func = func
            self.bind = bind
            self.max_retries = max_retries
            self.name = name or func.__name__
            self.request = SimpleNamespace(retries=0)

        def run(self, *args, **kwargs):
            self.request = SimpleNamespace(retries=0)
            if self.bind:
                return self._func(self, *args, **kwargs)
            return self._func(*args, **kwargs)

        def delay(self, *args, **kwargs):
            return self.run(*args, **kwargs)

        def retry(self, exc=None, countdown=None):
            self.request.retries += 1
            if exc is not None:
                raise exc
            raise RuntimeError("Task retried")

    class Celery:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            class _DummyConf(SimpleNamespace):
                def update(self, **kw):
                    for key, value in kw.items():
                        setattr(self, key, value)

            self.conf = _DummyConf()

        def task(self, *args, **kwargs):
            def decorator(func):
                return _TaskWrapper(
                    func,
                    bind=kwargs.get("bind", False),
                    max_retries=kwargs.get("max_retries", 0),
                    name=kwargs.get("name"),
                )

            return decorator

        def autodiscover_tasks(self, *args, **kwargs):
            return None

    task_failure = _Signal()

from src.config import settings
from src.utils.logging import get_logger

logger = get_logger(__name__)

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
    task_soft_time_limit=300,
    task_time_limit=360,
    task_reject_on_worker_lost=True,
    task_default_exchange_type="direct",
    task_routes={
        "src.jobs.parse_tasks.*": {"queue": "parsing"},
        "src.jobs.extraction_tasks.*": {"queue": "extraction"},
        "src.jobs.engine_tasks.*": {"queue": "default"},
        "src.jobs.recovery.*": {"queue": "default"},
    },
    task_default_queue="default",
)

celery_app.conf.task_queues = (
    Queue("parsing", Exchange("parsing", type="direct"), routing_key="parsing"),
    Queue("extraction", Exchange("extraction", type="direct"), routing_key="extraction"),
    Queue("default", Exchange("default", type="direct"), routing_key="default"),
    Queue("dead_letter", Exchange("dead_letter", type="direct"), routing_key="dead_letter"),
)
celery_app.conf.beat_schedule = {
    "recover-stuck-jobs": {
        "task": "src.jobs.recovery.recover_stuck_jobs_task",
        "schedule": 600.0,
    },
}


@task_failure.connect
def on_task_failure(sender=None, task_id=None, exception=None, **kwargs) -> None:
    logger.error(
        "Task failed permanently",
        task=getattr(sender, "name", None),
        task_id=task_id,
        error=str(exception) if exception is not None else None,
    )


from src.jobs import engine_tasks, extraction_tasks, parse_tasks, recovery  # noqa: E402, F401
