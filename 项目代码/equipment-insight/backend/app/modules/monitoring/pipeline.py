"""一次接入的本地事务：收据、监测状态、告警、通知与分析待办一起提交。"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.clock import as_utc
from app.domain.contracts import AlertRuleDraft, TelemetryPoint
from app.infrastructure.models import (
    AlertEventRow,
    AlertRuleRow,
    AnalysisRunRow,
    MonitoringStateRow,
    NotificationDeliveryRow,
    OutboxEventRow,
    TelemetryReceiptRow,
)
from app.modules.monitoring.engine import CompiledRule, Decision, MonitorState, evaluate

ACTIVE = ("OPEN", "ACKNOWLEDGED", "IN_PROGRESS")


def accept_point(session: Session, point: TelemetryPoint, now: datetime) -> dict:
    if _duplicate(session, point):
        return {"accepted": True, "counted": False, "action": "duplicate", "event_id": None}
    if point.quality.upper() != "GOOD":
        _save_receipt(session, point, "REJECTED")
        return {"accepted": True, "counted": False, "action": "rejected", "event_id": None}
    if _is_late(session, point):
        _save_receipt(session, point, "LATE")
        return {"accepted": True, "counted": False, "action": "late", "event_id": None}

    rules = _load_rules(session, point)
    key = _state_key(point)
    current, version = _load_state(session, key)
    previous_event_id = current.active_event_id
    decision = evaluate(point, rules, current, now)
    _save_receipt(session, point, "COUNTED")
    event_id = _apply(session, point, decision, now, previous_event_id)
    if decision.action == "open" and event_id is not None:
        decision.state.active_event_id = str(event_id)
    _save_state(session, key, version, decision.state)
    return {
        "accepted": True,
        "counted": True,
        "action": decision.action,
        "event_id": event_id,
    }


def _duplicate(session: Session, point: TelemetryPoint) -> bool:
    found = session.scalar(
        select(TelemetryReceiptRow.id).where(
            TelemetryReceiptRow.device_id == point.device_id,
            TelemetryReceiptRow.channel == point.channel,
            TelemetryReceiptRow.sample_id == point.sample_id,
        )
    )
    return found is not None


def _is_late(session: Session, point: TelemetryPoint) -> bool:
    watermark = session.scalar(
        select(func.max(TelemetryReceiptRow.source_time)).where(
            TelemetryReceiptRow.device_id == point.device_id,
            TelemetryReceiptRow.channel == point.channel,
            TelemetryReceiptRow.disposition == "COUNTED",
        )
    )
    return watermark is not None and as_utc(point.source_time) < as_utc(watermark)


def _save_receipt(session: Session, point: TelemetryPoint, disposition: str):
    session.add(
        TelemetryReceiptRow(
            plant_id=point.plant_id,
            device_id=point.device_id,
            channel=point.channel,
            sample_id=point.sample_id,
            value=point.value,
            unit=point.unit,
            source_time=point.source_time,
            quality=point.quality,
            disposition=disposition,
        )
    )
    session.flush()


def _load_rules(session: Session, point: TelemetryPoint) -> list[CompiledRule]:
    rows = session.scalars(
        select(AlertRuleRow).where(
            AlertRuleRow.plant_id == point.plant_id,
            AlertRuleRow.channel == point.channel,
            AlertRuleRow.enabled.is_(True),
            AlertRuleRow.archived.is_(False),
            or_(AlertRuleRow.device_id.is_(None), AlertRuleRow.device_id == point.device_id),
        )
    ).all()
    compiled = []
    for row in rows:
        compiled.append(CompiledRule(id=row.id, draft=AlertRuleDraft.model_validate(row.definition)))
    return compiled


def _state_key(point: TelemetryPoint) -> str:
    return f"{point.plant_id}|{point.device_id}|{point.channel}"


def _load_state(session: Session, key: str) -> tuple[MonitorState, int]:
    row = session.get(MonitoringStateRow, key)
    if row is None:
        return MonitorState(), 0
    payload = row.payload or {}
    silence = payload.get("silence_until")
    return (
        MonitorState(
            count=payload.get("count", 0),
            good_count=payload.get("good_count", 0),
            active_event_id=payload.get("active_event_id"),
            active_rule_id=payload.get("active_rule_id"),
            active_duration=payload.get("active_duration", 0),
            active_operator=payload.get("active_operator"),
            active_threshold=payload.get("active_threshold"),
            active_recovery_threshold=payload.get("active_recovery_threshold"),
            silence_until=datetime.fromisoformat(silence) if silence else None,
        ),
        row.version,
    )


def _save_state(session: Session, key: str, expected_version: int, state: MonitorState):
    payload = {
        "count": state.count,
        "good_count": state.good_count,
        "active_event_id": state.active_event_id,
        "active_rule_id": state.active_rule_id,
        "active_duration": state.active_duration,
        "active_operator": state.active_operator,
        "active_threshold": state.active_threshold,
        "active_recovery_threshold": state.active_recovery_threshold,
        "silence_until": state.silence_until.isoformat() if state.silence_until else None,
    }
    if expected_version == 0:
        session.add(MonitoringStateRow(state_key=key, version=1, payload=payload))
    else:
        row = session.get(MonitoringStateRow, key)
        row.version = expected_version + 1
        row.payload = payload
    session.flush()


def _apply(
    session: Session,
    point: TelemetryPoint,
    decision: Decision,
    now: datetime,
    previous_event_id: str | None,
) -> str | None:
    if decision.action == "open" and decision.rule is not None:
        return str(_open_event(session, point, decision, now).id)
    if decision.action == "upgrade" and decision.rule is not None:
        event = _active_event(session, point) or _event_from_id(session, previous_event_id)
        if event is None or event.status not in ACTIVE:
            return str(_open_event(session, point, decision, now).id)
        event.rule_id = decision.rule.id
        event.evidence = _evidence(point, decision, event.evidence)
        event.version += 1
        _queue_notifications(session, event, decision, now, "upgrade", point)
        return str(event.id)
    if decision.action == "ongoing":
        event = _active_event(session, point)
        if event is None:
            return None
        event.evidence = _evidence(point, decision, event.evidence)
        event.version += 1
        if decision.notify and decision.rule is not None:
            _queue_notifications(session, event, decision, now, "repeat", point)
        return str(event.id)
    if decision.action == "recovered":
        event = _event_from_id(session, previous_event_id)
        if event is not None and event.status != "CLOSED":
            event.status = "RECOVERED"
            event.recovered_at = point.source_time
            event.version += 1
            event.evidence = {**event.evidence, "recovered_value": point.value}
            return str(event.id)
    if decision.state.active_event_id:
        return decision.state.active_event_id
    return previous_event_id


def _event_from_id(session: Session, event_id: str | None) -> AlertEventRow | None:
    if not event_id:
        return None
    return session.get(AlertEventRow, UUID(event_id))


def _active_event(session: Session, point: TelemetryPoint) -> AlertEventRow | None:
    return session.scalar(
        select(AlertEventRow).where(
            AlertEventRow.device_id == point.device_id,
            AlertEventRow.channel == point.channel,
            AlertEventRow.status.in_(ACTIVE),
        )
    )


def _open_event(session: Session, point: TelemetryPoint, decision: Decision, now: datetime) -> AlertEventRow:
    event = AlertEventRow(
        event_key=f"{point.device_id}:{point.channel}:{point.source_time.isoformat()}:{uuid4().hex[:8]}",
        plant_id=point.plant_id,
        device_id=point.device_id,
        channel=point.channel,
        rule_id=decision.rule.id,
        status="OPEN",
        version=1,
        source_time=point.source_time,
        evidence=_evidence(point, decision, {}),
    )
    session.add(event)
    session.flush()
    if decision.analyze:
        _queue_analysis(session, event, now)
    if decision.notify:
        _queue_notifications(session, event, decision, now, "open", point)
    return event


def _evidence(point: TelemetryPoint, decision: Decision, previous: dict) -> dict:
    sample = {
        "sample_id": point.sample_id,
        "value": point.value,
        "unit": point.unit,
        "source_time": point.source_time.isoformat(),
        "quality": point.quality,
        "channel": point.channel,
    }
    rule = decision.rule.draft.model_dump(mode="json") if decision.rule else previous.get("rule")
    return {
        "trigger": previous.get("trigger") or sample,
        "latest": sample,
        "count": decision.state.count,
        "rule": rule,
        "notification_gap": None if (decision.rule and decision.rule.draft.recipients) else "NO_RECIPIENT",
    }


def _queue_analysis(session: Session, event: AlertEventRow, now: datetime):
    run = AnalysisRunRow(
        request_key=f"event:{event.id}",
        event_id=event.id,
        status="QUEUED",
        result={},
    )
    session.add(run)
    session.flush()
    session.add(
        OutboxEventRow(
            event_key=f"analysis:{run.id}",
            kind="AGENT_ANALYSIS",
            reference_id=run.id,
            status="PENDING",
            available_at=now,
            payload={"run_id": str(run.id)},
        )
    )


def _queue_notifications(session, event, decision: Decision, now: datetime, reason: str, point: TelemetryPoint):
    recipients = decision.rule.draft.recipients if decision.rule else []
    if not recipients:
        event.evidence = {**event.evidence, "notification_gap": "NO_RECIPIENT"}
        return
    marker = point.sample_id if reason == "repeat" else reason
    for person in recipients:
        delivery_key = f"{event.id}:{marker}:{person.channel}:{person.post}"
        if session.scalar(
            select(NotificationDeliveryRow.id).where(NotificationDeliveryRow.delivery_key == delivery_key)
        ):
            continue
        delivery = NotificationDeliveryRow(
            delivery_key=delivery_key,
            event_id=event.id,
            post=person.post,
            channel=person.channel,
            address=person.address,
            request_id=delivery_key,
            status="PENDING",
            receipt={},
        )
        session.add(delivery)
        session.flush()
        session.add(
            OutboxEventRow(
                event_key=f"notify:{delivery.id}",
                kind="NOTIFY",
                reference_id=delivery.id,
                status="PENDING",
                available_at=now,
                payload={"delivery_id": str(delivery.id)},
            )
        )
