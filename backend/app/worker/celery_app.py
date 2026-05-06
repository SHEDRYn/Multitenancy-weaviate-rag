from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "rag_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=3600,
    # По одной задаче на воркер: документы тяжёлые (embedding модель в памяти)
    worker_prefetch_multiplier=1,
    # Ack после выполнения — задача не потеряется при краше воркера
    task_acks_late=True,
    worker_reject_on_worker_lost=True,
    timezone="UTC",
)

# Периодические задачи: автоуправление состояниями тенантов
celery_app.conf.beat_schedule = {
    "tenant-controller": {
        "task": "app.worker.tasks.manage_tenant_states",
        "schedule": 6 * 3600,   # каждые 6 часов
    },
}
