from celery import Celery
from kombu import Queue

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "videomind_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    broker_connection_retry=False,
    broker_connection_retry_on_startup=False,
    broker_connection_max_retries=0,
    broker_transport_options={"socket_connect_timeout": 1.0, "socket_timeout": 1.0, "max_retries": 0},
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue="video_pipeline",
    task_queues=(
        Queue("video_validation"),
        Queue("video_pipeline"),
        Queue("segment_workers"),
    ),
    task_routes={
        "videomind.process_video_job": {"queue": "video_pipeline"},
        "videomind.process_segment_task": {"queue": "segment_workers"},
    },
)
