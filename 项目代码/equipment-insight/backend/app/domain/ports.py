from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.contracts import AlertRuleDraft, AnalysisResult, TelemetryPoint


class TelemetrySource(Protocol):
    async def receive(self) -> TelemetryPoint: ...


class HistoricalTelemetry(Protocol):
    async def query_window(
        self, device_id: str, start: datetime, end: datetime
    ) -> list[TelemetryPoint]: ...


class AlertRuleRepository(Protocol):
    async def list_active(
        self, plant_id: str, device_id: str, channel: str
    ) -> list[AlertRuleDraft]: ...


class NotificationGateway(Protocol):
    def send(self, delivery_id: UUID) -> dict: ...
    def query_receipt(self, request_id: str) -> dict: ...


class KnowledgeSearch(Protocol):
    def search(self, model: str, symptoms: list[str]) -> list[dict]: ...


class AnalysisModel(Protocol):
    def analyze(self, evidence: dict, passages: list[dict]) -> AnalysisResult: ...


class UnitOfWork(Protocol):
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...

    # 告警、证据、Outbox 必须在同一本地事务内。


class MonitoringStateStore(Protocol):
    async def load(self, key: str) -> dict: ...
    async def compare_and_set(
        self, key: str, expected_version: int, state: dict, ttl_seconds: int
    ) -> bool: ...

    # 连续计数、沉默窗口与去重必须原子处理，恢复策略由具体适配器实现。
