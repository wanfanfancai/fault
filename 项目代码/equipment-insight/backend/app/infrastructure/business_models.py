"""菜单对应的业务表。结构与 sql/business_tables.sql 一致。API 启动不建表。"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.models import RecordMixin, Base


class ProductionLineRow(RecordMixin, Base):
    __tablename__ = "production_lines"
    __table_args__ = (
        UniqueConstraint("plant_id", "line_code", name="uq_production_line"),
        CheckConstraint("line_kind IN ('production', 'utility')", name="ck_line_kind"),
    )
    plant_id: Mapped[str] = mapped_column(String(80))
    line_code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(80))
    line_kind: Mapped[str] = mapped_column(String(20))
    supervisor_name: Mapped[str] = mapped_column(String(80), default="")


class EquipmentRow(RecordMixin, Base):
    __tablename__ = "equipment"
    __table_args__ = (
        UniqueConstraint("device_id", name="uq_equipment_device"),
        CheckConstraint(
            "status IN ('in_service', 'stopped', 'scrapped')",
            name="ck_equipment_status",
        ),
    )
    plant_id: Mapped[str] = mapped_column(String(80))
    device_id: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    equipment_type: Mapped[str] = mapped_column(String(80))
    line_id: Mapped[UUID] = mapped_column(ForeignKey("production_lines.id"))
    owner_name: Mapped[str] = mapped_column(String(80), default="")
    model_key: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(20), default="in_service")


class EquipmentChannelRow(RecordMixin, Base):
    __tablename__ = "equipment_channels"
    __table_args__ = (
        UniqueConstraint("device_id", "channel", name="uq_equipment_channel"),
    )
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"))
    channel: Mapped[str] = mapped_column(String(80))
    unit: Mapped[str] = mapped_column(String(40), default="")
    description: Mapped[str] = mapped_column(Text, default="")


class RuntimeDailyRow(RecordMixin, Base):
    __tablename__ = "runtime_daily"
    __table_args__ = (
        UniqueConstraint("device_id", "stat_date", name="uq_runtime_day"),
        CheckConstraint(
            "running_seconds >= 0 AND stopped_seconds >= 0 AND alert_seconds >= 0 AND sample_count >= 0",
            name="ck_runtime_non_negative",
        ),
    )
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"))
    stat_date: Mapped[date] = mapped_column(Date)
    running_seconds: Mapped[int] = mapped_column(Integer, default=0)
    stopped_seconds: Mapped[int] = mapped_column(Integer, default=0)
    alert_seconds: Mapped[int] = mapped_column(Integer, default=0)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)


class RepairOrderRow(RecordMixin, Base):
    __tablename__ = "repair_orders"
    __table_args__ = (
        UniqueConstraint("order_no", name="uq_repair_order_no"),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'waiting_parts', 'done', 'cancelled')",
            name="ck_repair_status",
        ),
    )
    order_no: Mapped[str] = mapped_column(String(40))
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"), index=True)
    alert_event_id: Mapped[UUID | None] = mapped_column(ForeignKey("alert_events.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    assignee: Mapped[str | None] = mapped_column(String(80), nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    opened_by: Mapped[str] = mapped_column(String(80))
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)


class InspectionRecordRow(RecordMixin, Base):
    __tablename__ = "inspection_records"
    __table_args__ = (
        UniqueConstraint("device_id", "shift_date", "shift_code", name="uq_inspection_shift"),
        CheckConstraint("status IN ('open', 'done', 'missed')", name="ck_inspection_status"),
    )
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"))
    shift_date: Mapped[date] = mapped_column(Date)
    shift_code: Mapped[str] = mapped_column(String(40))
    actor: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="open")


class InspectionItemRow(RecordMixin, Base):
    __tablename__ = "inspection_items"
    __table_args__ = (
        CheckConstraint("result IN ('pending', 'pass', 'fail')", name="ck_inspection_item_result"),
    )
    record_id: Mapped[UUID] = mapped_column(ForeignKey("inspection_records.id"), index=True)
    item_name: Mapped[str] = mapped_column(String(120))
    result: Mapped[str] = mapped_column(String(20), default="pending")
    note: Mapped[str] = mapped_column(Text, default="")


class MaintenancePlanRow(RecordMixin, Base):
    __tablename__ = "maintenance_plans"
    __table_args__ = (
        CheckConstraint("interval_hours > 0", name="ck_maintenance_interval"),
        CheckConstraint("last_runtime_hours >= 0", name="ck_maintenance_last_hours"),
    )
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    interval_hours: Mapped[int] = mapped_column(Integer)
    last_runtime_hours: Mapped[int] = mapped_column(Integer, default=0)


class MaintenanceOrderRow(RecordMixin, Base):
    __tablename__ = "maintenance_orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'done', 'cancelled')",
            name="ck_maintenance_order_status",
        ),
        CheckConstraint("due_runtime_hours >= 0", name="ck_maintenance_due_hours"),
    )
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("maintenance_plans.id"), index=True)
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    due_runtime_hours: Mapped[int] = mapped_column(Integer)
    assignee: Mapped[str | None] = mapped_column(String(80), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SparePartRow(RecordMixin, Base):
    __tablename__ = "spare_parts"
    __table_args__ = (
        UniqueConstraint("part_code", name="uq_spare_part_code"),
        CheckConstraint("stock_qty >= 0", name="ck_spare_stock"),
    )
    part_code: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(120))
    equipment_type: Mapped[str] = mapped_column(String(80), default="")
    unit: Mapped[str] = mapped_column(String(20), default="件")
    stock_qty: Mapped[int] = mapped_column(Integer, default=0)


class SpareIssueRow(RecordMixin, Base):
    __tablename__ = "spare_issues"
    __table_args__ = (
        CheckConstraint("qty > 0", name="ck_spare_issue_qty"),
        CheckConstraint("status IN ('requested', 'issued', 'cancelled')", name="ck_spare_issue_status"),
    )
    spare_part_id: Mapped[UUID] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    repair_order_id: Mapped[UUID | None] = mapped_column(ForeignKey("repair_orders.id"), nullable=True, index=True)
    qty: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="requested")
    requested_by: Mapped[str] = mapped_column(String(80))
    issued_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProductionOrderRow(RecordMixin, Base):
    __tablename__ = "production_orders"
    __table_args__ = (
        UniqueConstraint("order_no", name="uq_production_order_no"),
        CheckConstraint("planned_qty >= 0 AND remaining_qty >= 0", name="ck_production_qty"),
        CheckConstraint("status IN ('running', 'held', 'finished')", name="ck_production_order_status"),
    )
    order_no: Mapped[str] = mapped_column(String(40))
    line_id: Mapped[UUID] = mapped_column(ForeignKey("production_lines.id"), index=True)
    product_name: Mapped[str] = mapped_column(String(120))
    planned_qty: Mapped[int] = mapped_column(Integer)
    remaining_qty: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="running")


class DowntimeRecordRow(RecordMixin, Base):
    __tablename__ = "downtime_records"
    device_id: Mapped[str] = mapped_column(String(100), ForeignKey("equipment.device_id"), index=True)
    alert_event_id: Mapped[UUID | None] = mapped_column(ForeignKey("alert_events.id"), nullable=True, index=True)
    production_order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_orders.id"), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")


class DowntimeLineImpactRow(RecordMixin, Base):
    __tablename__ = "downtime_line_impacts"
    __table_args__ = (UniqueConstraint("downtime_id", "line_id", name="uq_downtime_line"),)
    downtime_id: Mapped[UUID] = mapped_column(ForeignKey("downtime_records.id"))
    line_id: Mapped[UUID] = mapped_column(ForeignKey("production_lines.id"))


class QualityHoldRow(RecordMixin, Base):
    __tablename__ = "quality_holds"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'passed', 'rejected')", name="ck_quality_hold_status"),
    )
    production_order_id: Mapped[UUID] = mapped_column(ForeignKey("production_orders.id"), index=True)
    alert_event_id: Mapped[UUID | None] = mapped_column(ForeignKey("alert_events.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    inspector: Mapped[str | None] = mapped_column(String(80), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")


class ShiftHandoverRow(RecordMixin, Base):
    __tablename__ = "shift_handovers"
    __table_args__ = (
        UniqueConstraint("line_id", "shift_date", "shift_code", name="uq_handover_shift"),
    )
    line_id: Mapped[UUID] = mapped_column(ForeignKey("production_lines.id"))
    shift_date: Mapped[date] = mapped_column(Date)
    shift_code: Mapped[str] = mapped_column(String(40))
    from_actor: Mapped[str] = mapped_column(String(80))
    to_actor: Mapped[str] = mapped_column(String(80), default="")


class ShiftHandoverItemRow(RecordMixin, Base):
    __tablename__ = "shift_handover_items"
    __table_args__ = (
        CheckConstraint(
            "item_kind IN ('open_alert', 'open_repair', 'spare_pending', 'quality_hold')",
            name="ck_handover_item_kind",
        ),
    )
    handover_id: Mapped[UUID] = mapped_column(ForeignKey("shift_handovers.id"), index=True)
    item_kind: Mapped[str] = mapped_column(String(40))
    reference_id: Mapped[UUID]
    note: Mapped[str] = mapped_column(Text, default="")


class KnowledgeCaseRow(RecordMixin, Base):
    __tablename__ = "knowledge_cases"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_review', 'accepted', 'rejected')",
            name="ck_knowledge_case_status",
        ),
    )
    alert_event_id: Mapped[UUID] = mapped_column(ForeignKey("alert_events.id"), index=True)
    passage_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_passages.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending_review")
    summary: Mapped[str] = mapped_column(Text, default="")
    reviewer: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
