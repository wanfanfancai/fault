"""SQLAlchemy database models."""

import json
from datetime import datetime
from sqlalchemy import Boolean, Column, Date, Integer, String, Float, DateTime, Text, Enum
from sqlalchemy.ext.declarative import declarative_base
import enum

Base = declarative_base()


def utc_iso(value):
    """Serialize a naive UTC datetime with an explicit Z suffix."""
    if value is None:
        return None
    text = value.isoformat()
    if getattr(value, "tzinfo", None) is None:
        return text + "Z"
    return text


class AlertLevel(str, enum.Enum):
    """Alert level enumeration."""
    NORMAL = "正常"
    WARNING = "警告"
    CRITICAL = "严重"


class DeviceType(str, enum.Enum):
    """Device type enumeration."""
    MOTOR = "电机"
    FAN = "风机"
    PUMP = "水泵"


class FaultType(str, enum.Enum):
    """Fault type enumeration."""
    BEARING_WEAR = "轴承磨损"
    OVERLOAD = "过载运行"
    COOLING_FAILURE = "散热异常"
    LUBRICATION_INSUFFICIENT = "润滑不足"
    LEAKAGE = "泄漏故障"
    NORMAL = "正常"


class MaintenanceAction(str, enum.Enum):
    """Maintenance action enumeration."""
    CONTINUE = "继续运行"
    REDUCE_LOAD = "降载运行"
    INSPECT_24H = "24小时内检修"
    STOP_IMMEDIATELY = "立即停机"
    REPLACE_PARTS = "更换零部件"


class SensorLog(Base):
    """Sensor data log table."""
    __tablename__ = "sensor_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(50), index=True, nullable=False)
    device_type = Column(String(20), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    temperature = Column(Float, nullable=False)
    vibration = Column(Float, nullable=False)
    current = Column(Float, nullable=False)
    pressure = Column(Float, nullable=False)
    alert_level = Column(String(20), default=AlertLevel.NORMAL.value)
    
    def to_dict(self):
        """Convert to dictionary."""
        return {
            "id": self.id,
            "device_id": self.device_id,
            "device_type": self.device_type,
            "timestamp": utc_iso(self.timestamp),
            "temperature": self.temperature,
            "vibration": self.vibration,
            "current": self.current,
            "pressure": self.pressure,
            "alert_level": self.alert_level,
        }


class FaultLog(Base):
    """Fault diagnosis log table."""
    __tablename__ = "fault_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(50), index=True, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    alert_level = Column(String(20), nullable=False)
    fault_type = Column(String(50), nullable=False)
    probability = Column(Float, nullable=False)
    diagnosis_detail = Column(Text)
    
    def to_dict(self):
        """Convert to dictionary."""
        return {
            "id": self.id,
            "device_id": self.device_id,
            "timestamp": utc_iso(self.timestamp),
            "alert_level": self.alert_level,
            "fault_type": self.fault_type,
            "probability": self.probability,
            "diagnosis_detail": self.diagnosis_detail,
        }


class WorkOrder(Base):
    """Work order table."""
    __tablename__ = "work_orders"
    
    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, index=True, nullable=False)
    device_id = Column(String(50), index=True, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    fault_type = Column(String(50), nullable=False)
    maintenance_action = Column(String(50), nullable=False)
    priority = Column(String(20), nullable=False)
    status = Column(String(20), default="待处理")
    description = Column(Text)
    assigned_to = Column(String(100))
    order_kind = Column(String(20), default="故障")
    escalation = Column(Text)
    spare_note = Column(Text)
    check_stage = Column(String(50))
    part_name = Column(String(100))
    resume_action = Column(String(50))
    repeat_note = Column(Text)
    acknowledged = Column(Boolean, default=False)
    
    def to_dict(self):
        """Convert to dictionary."""
        return {
            "id": self.id,
            "order_number": self.order_number,
            "device_id": self.device_id,
            "timestamp": utc_iso(self.timestamp),
            "fault_type": self.fault_type,
            "maintenance_action": self.maintenance_action,
            "priority": self.priority,
            "status": self.status,
            "description": self.description,
            "assigned_to": self.assigned_to,
            "order_kind": self.order_kind or "故障",
            "escalation": self.escalation,
            "spare_note": self.spare_note,
            "check_stage": self.check_stage,
            "part_name": self.part_name,
            "resume_action": self.resume_action,
            "repeat_note": self.repeat_note,
            "acknowledged": bool(self.acknowledged),
        }


class QualityAlert(Base):
    """Quality hold raised when a production order is affected by equipment alerts."""
    __tablename__ = "quality_alerts"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    production_order = Column(String(50), index=True, nullable=False)
    product = Column(String(100), nullable=False)
    quantity = Column(Integer, nullable=False)
    line_id = Column(String(50), nullable=False)
    line_name = Column(String(50), nullable=False)
    alert_level = Column(String(20), nullable=False)
    action = Column(String(200), nullable=False)
    detail = Column(Text)
    status = Column(String(20), default="待处理")
    cause_devices = Column(String(200))
    inspection_items = Column(String(200))
    sample_passed = Column(Integer, default=0)
    escalation = Column(Text)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": utc_iso(self.timestamp),
            "production_order": self.production_order,
            "product": self.product,
            "quantity": self.quantity,
            "line_id": self.line_id,
            "line_name": self.line_name,
            "alert_level": self.alert_level,
            "action": self.action,
            "detail": self.detail,
            "status": self.status,
            "cause_devices": self.cause_devices,
            "inspection_items": self.inspection_items,
            "sample_passed": self.sample_passed or 0,
            "escalation": self.escalation,
        }


class SparePart(Base):
    """Stock row used when a repair needs a replacement part."""
    __tablename__ = "spare_parts"

    id = Column(Integer, primary_key=True, index=True)
    part_name = Column(String(100), nullable=False)
    device_id = Column(String(50), default="")
    device_type = Column(String(20), default="")
    fault_type = Column(String(50), nullable=False)
    stock = Column(Integer, nullable=False, default=0)
    lead_days = Column(Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "part_name": self.part_name,
            "device_id": self.device_id,
            "device_type": self.device_type,
            "fault_type": self.fault_type,
            "stock": self.stock,
            "lead_days": self.lead_days,
        }


class DeviceMeter(Base):
    """Runtime hour meter that drives planned maintenance."""
    __tablename__ = "device_meters"

    device_id = Column(String(50), primary_key=True)
    task = Column(String(100), nullable=False)
    interval_hours = Column(Integer, nullable=False)
    hours = Column(Float, nullable=False, default=0)
    assigned_to = Column(String(100), nullable=False)
    updated_at = Column(DateTime)

    def to_dict(self):
        remaining = round(self.interval_hours - self.hours, 1)
        if remaining <= 0:
            state = "超期"
        elif remaining <= self.interval_hours * 0.1:
            state = "预警"
        else:
            state = "未到期"
        return {
            "device_id": self.device_id,
            "task": self.task,
            "interval_hours": self.interval_hours,
            "hours": self.hours,
            "remaining_hours": remaining,
            "assigned_to": self.assigned_to,
            "state": state,
            "updated_at": utc_iso(self.updated_at),
        }


class EnergyRecord(Base):
    """Estimated three-phase power for one device in a diagnosis run."""
    __tablename__ = "energy_records"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    device_id = Column(String(50), index=True, nullable=False)
    device_name = Column(String(100), nullable=False)
    line_name = Column(String(50), nullable=False)
    current_a = Column(Float, nullable=False)
    power_kw = Column(Float, nullable=False)
    baseline_kw = Column(Float, nullable=False)
    deviation_pct = Column(Float, nullable=False)
    status = Column(String(20), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": utc_iso(self.timestamp),
            "device_id": self.device_id,
            "device_name": self.device_name,
            "line_name": self.line_name,
            "current_a": self.current_a,
            "power_kw": self.power_kw,
            "baseline_kw": self.baseline_kw,
            "deviation_pct": self.deviation_pct,
            "status": self.status,
        }


class DeviceRecovery(Base):
    """One pending restored sample after a fault or energy order is finished."""
    __tablename__ = "device_recoveries"

    device_id = Column(String(50), primary_key=True)
    kind = Column(String(20), primary_key=True)
    pending = Column(Boolean, default=True, nullable=False)
    source_order = Column(String(50))


class SensorCalibration(Base):
    """Due date for one sensor channel. Completing calibration writes the next date."""
    __tablename__ = "sensor_calibrations"

    device_id = Column(String(50), primary_key=True)
    channel = Column(String(20), primary_key=True)
    due_date = Column(Date, nullable=False)

    def to_dict(self):
        return {
            "device_id": self.device_id,
            "channel": self.channel,
            "due_date": self.due_date.isoformat() if self.due_date else None,
        }


class LineLoss(Base):
    """Booked cost of pieces held while a line cannot release."""
    __tablename__ = "line_losses"

    id = Column(Integer, primary_key=True, index=True)
    line_id = Column(String(50), index=True, nullable=False)
    production_order = Column(String(100), default="")
    pieces = Column(Integer, nullable=False, default=0)
    amount = Column(Float, nullable=False, default=0)
    status = Column(String(20), default="未结")
    opened_at = Column(DateTime, default=datetime.utcnow)
    closed_at = Column(DateTime)

    def to_dict(self):
        return {
            "id": self.id,
            "line_id": self.line_id,
            "production_order": self.production_order,
            "pieces": self.pieces,
            "amount": self.amount,
            "status": self.status,
            "opened_at": utc_iso(self.opened_at),
            "closed_at": utc_iso(self.closed_at),
        }


class ProductionBatch(Base):
    """Open production quantity. Reporting output reduces what a hold can cost."""
    __tablename__ = "production_batches"

    order_no = Column(String(50), primary_key=True)
    line_id = Column(String(50), nullable=False)
    product = Column(String(100), nullable=False)
    quantity = Column(Integer, nullable=False)
    remaining = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    inspection = Column(String(200), default="")

    def to_dict(self):
        return {
            "order_no": self.order_no,
            "line_id": self.line_id,
            "product": self.product,
            "quantity": self.quantity,
            "remaining": self.remaining,
            "unit_price": self.unit_price,
            "inspection": self.inspection,
        }


class ShiftHandover(Base):
    """A shift leader's confirmation of the open items at handover."""
    __tablename__ = "shift_handovers"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    confirmer = Column(String(100), nullable=False)
    critical_count = Column(Integer, default=0)
    urgent_count = Column(Integer, default=0)
    quality_count = Column(Integer, default=0)
    calibration_count = Column(Integer, default=0)
    note = Column(Text)
    payload = Column(Text)

    def to_dict(self):
        try:
            handed = json.loads(self.payload) if self.payload else None
        except json.JSONDecodeError:
            handed = None
        return {
            "id": self.id,
            "timestamp": utc_iso(self.timestamp),
            "confirmer": self.confirmer,
            "critical_count": self.critical_count,
            "urgent_count": self.urgent_count,
            "quality_count": self.quality_count,
            "calibration_count": self.calibration_count,
            "note": self.note,
            "payload": handed,
        }


class WorkflowRun(Base):
    """One diagnosis pass, stored so the workflow page can show that run."""
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    summary = Column(String(300), nullable=False)
    trace = Column(Text, nullable=False)

    def to_dict(self):
        try:
            payload = json.loads(self.trace) if self.trace else {}
        except json.JSONDecodeError:
            payload = {}
        return {
            "id": self.id,
            "timestamp": utc_iso(self.timestamp),
            "summary": self.summary,
            "trace": payload,
        }


class Report(Base):
    """Report table."""
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String(50), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    summary = Column(Text)
    created_by = Column(String(100), default="System")
    
    def to_dict(self):
        """Convert to dictionary."""
        return {
            "id": self.id,
            "report_type": self.report_type,
            "timestamp": utc_iso(self.timestamp),
            "title": self.title,
            "content": self.content,
            "summary": self.summary,
            "created_by": self.created_by,
        }
