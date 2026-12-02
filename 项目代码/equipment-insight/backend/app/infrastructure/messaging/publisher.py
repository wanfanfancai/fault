from app.infrastructure.messaging.contracts import (
    ANALYSIS_QUEUE,
    ANALYSIS_TASK,
    NOTIFICATION_QUEUE,
    NOTIFICATION_TASK,
    OutboxMessage,
    TaskKind,
)


class CeleryTaskPublisher:
    def __init__(self, client=None):
        if client is None:
            from app.workers.celery_app import celery_app

            client = celery_app
        self.client = client

    def publish(self, message: OutboxMessage) -> str:
        if message.kind == TaskKind.NOTIFY:
            name, queue, key = NOTIFICATION_TASK, NOTIFICATION_QUEUE, "delivery_id"
        else:
            name, queue, key = ANALYSIS_TASK, ANALYSIS_QUEUE, "run_id"
        task_id = str(message.outbox_id)
        self.client.send_task(
            name, kwargs={key: str(message.reference_id)}, queue=queue, task_id=task_id
        )
        # Broker 确认不代表业务完成；相同 task_id 不会让 Celery 自动业务去重。
        return task_id
