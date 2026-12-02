from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict

NOTIFICATION_QUEUE = "notifications"
ANALYSIS_QUEUE = "analysis"
NOTIFICATION_TASK = "insight.notifications.deliver"
ANALYSIS_TASK = "insight.analysis.run"


class TaskKind(StrEnum):
    NOTIFY = "NOTIFY"
    AGENT_ANALYSIS = "AGENT_ANALYSIS"


class OutboxMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outbox_id: UUID
    kind: TaskKind
    reference_id: UUID  # delivery_id 或 run_id，不把完整历史塞入 Broker。
