from datetime import time
from enum import StrEnum
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TelemetryPoint(Contract):
    sample_id: str = Field(min_length=1, max_length=160)
    plant_id: str = Field(min_length=1)
    device_id: str = Field(min_length=1)
    channel: str = Field(min_length=1)
    value: float = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1)
    source_time: AwareDatetime
    quality: str = Field(min_length=1)
    sequence: int | None = Field(default=None, ge=0)


class RuleOperator(StrEnum):
    GE = ">="
    LT = "<"


class AlertRecipient(Contract):
    post: str = Field(min_length=1, max_length=80)
    channel: str = Field(default="inbox", min_length=1, max_length=40)
    address: str = Field(default="", max_length=160)


class AlertRuleDraft(Contract):
    name: str = Field(min_length=1, max_length=100)
    plant_id: str = Field(min_length=1)
    product_key: str = Field(min_length=1)
    device_id: str | None = None  # None 表示产品通用规则。
    channel: str = Field(min_length=1)
    operator: RuleOperator
    threshold: float = Field(allow_inf_nan=False)
    recovery_threshold: float | None = Field(default=None, allow_inf_nan=False)
    duration_count: int = Field(ge=1)
    silence_seconds: int = Field(ge=0)
    # 未接手超过这个秒数才升级通知。不填就不升级，避免给旧规则凭空加时限。
    acknowledge_seconds: int | None = Field(default=None, ge=1)
    escalation_post: str = Field(default="", max_length=80)
    effective_start: time | None = None
    effective_end: time | None = None
    enabled: bool = True
    recipients: list[AlertRecipient] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_period(self):
        if (self.effective_start is None) != (self.effective_end is None):
            raise ValueError("生效时间的起点和终点必须同时提供")
        if self.device_id is not None and not self.device_id.strip():
            self.device_id = None
        if self.recovery_threshold is not None:
            if self.operator == RuleOperator.GE and self.recovery_threshold > self.threshold:
                raise ValueError("高限规则的恢复阈值不能高于报警阈值")
            if self.operator == RuleOperator.LT and self.recovery_threshold < self.threshold:
                raise ValueError("低限规则的恢复阈值不能低于报警阈值")
        return self


class KnowledgeDraft(Contract):
    model_key: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=8000)
    source: str = Field(min_length=1, max_length=160)
    revision: str = Field(min_length=1, max_length=40)


class RuleUpdate(Contract):
    expected_version: int = Field(ge=1)
    rule: AlertRuleDraft


class VersionedCommand(Contract):
    expected_version: int = Field(ge=1)
    note: str = Field(default="", max_length=2000)


class ProcessingFeedback(VersionedCommand):
    summary: str = Field(min_length=1, max_length=4000)
    evidence_refs: list[str] = Field(default_factory=list)


class AnalysisRequest(VersionedCommand):
    request_key: UUID


class NotificationTaskRef(Contract):
    delivery_id: UUID


class AnalysisTaskRef(Contract):
    run_id: UUID


class EvidenceRef(Contract):
    source: str
    reference: str
    observed_at: AwareDatetime | None = None


class Hypothesis(Contract):
    cause: str
    supporting: list[EvidenceRef]
    opposing: list[EvidenceRef] = Field(default_factory=list)
    missing_checks: list[str] = Field(default_factory=list)


class AnalysisResult(Contract):
    event_id: UUID
    hypotheses: list[Hypothesis]
    suggestions: list[str]
    uncertainties: list[str] = Field(default_factory=list)
    # 模型自报 confidence 不作为真实故障概率。
