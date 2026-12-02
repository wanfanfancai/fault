"""Celery 执行任务；RabbitMQ 分发消息；PostgreSQL 保存业务事实。"""

from celery import Celery
from kombu import Queue

from app.core.config import get_settings
from app.infrastructure.messaging.contracts import (
    ANALYSIS_QUEUE,
    ANALYSIS_TASK,
    NOTIFICATION_QUEUE,
    NOTIFICATION_TASK,
)

celery_app = Celery(
    "equipment_insight",
    broker=get_settings().broker_url.get_secret_value(),
    include=["app.workers.jobs"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    timezone="UTC",
    enable_utc=True,
    task_queues=(
        Queue(NOTIFICATION_QUEUE, durable=True),
        Queue(ANALYSIS_QUEUE, durable=True),
    ),
    task_routes={
        NOTIFICATION_TASK: {"queue": NOTIFICATION_QUEUE},
        ANALYSIS_TASK: {"queue": ANALYSIS_QUEUE},
    },
    task_default_delivery_mode="persistent",
    task_create_missing_queues=False,
    broker_transport_options={"confirm_publish": True},
    broker_connection_retry_on_startup=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=False,  # 完成幂等后单独设计失联接管，避免无限重投。
)
