"""业务事实表。API 启动不建表，由 Alembic 或测试中的 create_all 创建。"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    CheckConstraint,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonDoc = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


class RecordMixin:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class AlertRuleRow(RecordMixin, Base):
    __tablename__ = "alert_rules"
    name: Mapped[str] = mapped_column(String(100))
    plant_id: Mapped[str] = mapped_column(String(80), index=True)
    product_key: Mapped[str] = mapped_column(String(80), index=True)
    device_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(80), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    definition: Mapped[dict] = mapped_column(JsonDoc)


class RuleAuditRow(Base):
    __tablename__ = "rule_audits"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    rule_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("alert_rules.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(30))
    actor: Mapped[str] = mapped_column(String(80))
    note: Mapped[str] = mapped_column(Text, default="")
    definition: Mapped[dict] = mapped_column(JsonDoc)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class TelemetryReceiptRow(Base):
    __tablename__ = "telemetry_receipts"
    __table_args__ = (
        UniqueConstraint("device_id", "channel", "sample_id", name="uq_sample_once"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    plant_id: Mapped[str] = mapped_column(String(80))
    device_id: Mapped[str] = mapped_column(String(100), index=True)
    channel: Mapped[str] = mapped_column(String(80))
    sample_id: Mapped[str] = mapped_column(String(160))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(40))
    source_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    quality: Mapped[str] = mapped_column(String(40))
    disposition: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class MonitoringStateRow(Base):
    __tablename__ = "monitoring_states"
    state_key: Mapped[str] = mapped_column(String(220), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    payload: Mapped[dict] = mapped_column(JsonDoc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AlertEventRow(RecordMixin, Base):
    __tablename__ = "alert_events"
    __table_args__ = (
        Index(
            "uq_active_alert_channel",
            "device_id",
            "channel",
            unique=True,
            sqlite_where=text("status IN ('OPEN', 'ACKNOWLEDGED', 'IN_PROGRESS')"),
            postgresql_where=text("status IN ('OPEN', 'ACKNOWLEDGED', 'IN_PROGRESS')"),
        ),
    )
    event_key: Mapped[str] = mapped_column(String(220), unique=True)
    plant_id: Mapped[str] = mapped_column(String(80), index=True)
    device_id: Mapped[str] = mapped_column(String(100), index=True)
    channel: Mapped[str] = mapped_column(String(80))
    rule_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("alert_rules.id"))
    status: Mapped[str] = mapped_column(String(30), default="OPEN", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    evidence: Mapped[dict] = mapped_column(JsonDoc)
    source_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    recovered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assignee: Mapped[str | None] = mapped_column(String(80), nullable=True)


class OutboxEventRow(RecordMixin, Base):
    __tablename__ = "outbox_events"
    event_key: Mapped[str] = mapped_column(String(220), unique=True)
    kind: Mapped[str] = mapped_column(String(40))
    reference_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    lease_token: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JsonDoc, default=dict)


class NotificationDeliveryRow(RecordMixin, Base):
    __tablename__ = "notification_deliveries"
    delivery_key: Mapped[str] = mapped_column(String(220), unique=True)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("alert_events.id"), index=True)
    post: Mapped[str] = mapped_column(String(80))
    channel: Mapped[str] = mapped_column(String(40))
    address: Mapped[str] = mapped_column(String(160), default="")
    request_id: Mapped[str] = mapped_column(String(220), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    lease_token: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    receipt: Mapped[dict] = mapped_column(JsonDoc, default=dict)


class AnalysisRunRow(RecordMixin, Base):
    __tablename__ = "analysis_runs"
    request_key: Mapped[str] = mapped_column(String(220), unique=True)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("alert_events.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="QUEUED", index=True)
    lease_token: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[dict] = mapped_column(JsonDoc, default=dict)


class AnalysisReportRow(RecordMixin, Base):
    __tablename__ = "analysis_reports"
    run_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("analysis_runs.id"), unique=True)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("alert_events.id"), index=True)
    content: Mapped[dict] = mapped_column(JsonDoc)


class ProcessingRecordRow(Base):
    __tablename__ = "processing_records"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("alert_events.id"), index=True)
    event_version: Mapped[int] = mapped_column(Integer)
    actor: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(40))
    summary: Mapped[str] = mapped_column(Text)
    evidence_refs: Mapped[list] = mapped_column(JsonDoc, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class KnowledgePassageRow(RecordMixin, Base):
    __tablename__ = "knowledge_passages"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_review', 'accepted', 'withdrawn')",
            name="ck_knowledge_status",
        ),
    )
    model_key: Mapped[str] = mapped_column(String(80), index=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(160))
    revision: Mapped[str] = mapped_column(String(40))
    actor: Mapped[str] = mapped_column(String(80))
    # 新写入默认待审核。已有行由迁移补成 accepted，避免把旧资料突然藏起来。
    status: Mapped[str] = mapped_column(String(30), default="pending_review")


from app.infrastructure import business_models as business_models  # noqa: E402,F401
