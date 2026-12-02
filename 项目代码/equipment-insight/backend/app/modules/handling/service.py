from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import as_utc
from app.core.errors import Conflict, NotFound, NotRecovered
from app.domain.contracts import AlertRuleDraft, ProcessingFeedback, VersionedCommand
from app.infrastructure.models import (
    AlertEventRow,
    AnalysisRunRow,
    NotificationDeliveryRow,
    OutboxEventRow,
    ProcessingRecordRow,
    TelemetryReceiptRow,
)
from app.modules.alerting.service import event_summary
from app.modules.monitoring.engine import sample_recovered

CLOSABLE = {"ACKNOWLEDGED", "IN_PROGRESS", "RECOVERED"}


class HandlingService:
    def acknowledge(self, session: Session, event_id: UUID, command: VersionedCommand, actor: str):
        event = self._locked(session, event_id, command.expected_version)
        if event.status == "CLOSED":
            raise Conflict("已关闭的告警不能接手")
        if event.status == "OPEN":
            event.status = "ACKNOWLEDGED"
        event.assignee = actor
        event.version += 1
        return event

    def feedback(self, session: Session, event_id: UUID, body: ProcessingFeedback, actor: str, role: str):
        event = self._locked(session, event_id, body.expected_version)
        if event.status == "CLOSED":
            raise Conflict("已关闭的告警不能再写处理反馈")
        if event.status == "OPEN":
            raise Conflict("请先接手，再写处理反馈")
        session.add(
            ProcessingRecordRow(
                event_id=event.id,
                event_version=event.version,
                actor=actor,
                role=role,
                summary=body.summary,
                evidence_refs=body.evidence_refs,
            )
        )
        if event.status != "RECOVERED":
            event.status = "IN_PROGRESS"
        event.version += 1
        return event

    def close(self, session: Session, event_id: UUID, command: VersionedCommand, actor: str, now: datetime):
        event = self._locked(session, event_id, command.expected_version)
        if event.status == "CLOSED":
            raise Conflict("告警已经关闭")
        if event.status not in CLOSABLE:
            raise Conflict("尚未接手，不能关闭")
        feedback = session.scalar(
            select(ProcessingRecordRow)
            .where(ProcessingRecordRow.event_id == event.id)
            .order_by(ProcessingRecordRow.created_at.desc())
        )
        if feedback is None:
            raise NotRecovered("还没有处理反馈，不能关闭")
        if not self._recovered_after(session, event, feedback.created_at):
            raise NotRecovered("处理后的新测点尚未稳定恢复，不能关闭")
        event.status = "CLOSED"
        event.closed_at = now
        event.version += 1
        self._queue_close_notice(session, event, now)
        return event

    def detail(self, session: Session, event_id: UUID) -> dict:
        event = session.get(AlertEventRow, event_id)
        if event is None:
            raise NotFound("告警不存在")
        notifications = session.scalars(
            select(NotificationDeliveryRow).where(NotificationDeliveryRow.event_id == event.id)
        ).all()
        runs = session.scalars(select(AnalysisRunRow).where(AnalysisRunRow.event_id == event.id)).all()
        feedback = session.scalars(
            select(ProcessingRecordRow).where(ProcessingRecordRow.event_id == event.id)
        ).all()
        return {
            "event": {**event_summary(event), "evidence": event.evidence},
            "notifications": [
                {
                    "id": str(row.id),
                    "post": row.post,
                    "channel": row.channel,
                    "status": row.status,
                    "request_id": row.request_id,
                    "receipt": row.receipt,
                }
                for row in notifications
            ],
            "analyses": [
                {"id": str(row.id), "status": row.status, "request_key": row.request_key, "result": row.result}
                for row in runs
            ],
            "feedback": [
                {
                    "id": str(row.id),
                    "actor": row.actor,
                    "role": row.role,
                    "summary": row.summary,
                    "created_at": row.created_at.isoformat(),
                }
                for row in feedback
            ],
        }

    def _recovered_after(self, session: Session, event: AlertEventRow, after: datetime) -> bool:
        rule_payload = (event.evidence or {}).get("rule")
        if not rule_payload:
            return False
        draft = AlertRuleDraft.model_validate(rule_payload)
        rows = session.scalars(
            select(TelemetryReceiptRow)
            .where(
                TelemetryReceiptRow.device_id == event.device_id,
                TelemetryReceiptRow.channel == event.channel,
                TelemetryReceiptRow.disposition == "COUNTED",
            )
            .order_by(TelemetryReceiptRow.source_time.asc())
        ).all()
        rows = [row for row in rows if as_utc(row.source_time) >= as_utc(after)]
        trailing = 0
        for row in rows:
            if sample_recovered(draft, row.value):
                trailing += 1
            else:
                trailing = 0
        return trailing >= draft.duration_count

    def _queue_close_notice(self, session: Session, event: AlertEventRow, now: datetime):
        recipients = ((event.evidence or {}).get("rule") or {}).get("recipients") or []
        if not recipients:
            event.evidence = {**event.evidence, "close_notification_gap": "NO_RECIPIENT"}
            return
        for person in recipients:
            delivery_key = f"{event.id}:close:{person['channel']}:{person['post']}"
            delivery = NotificationDeliveryRow(
                delivery_key=delivery_key,
                event_id=event.id,
                post=person["post"],
                channel=person["channel"],
                address=person.get("address") or "",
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

    def _locked(self, session: Session, event_id: UUID, expected_version: int) -> AlertEventRow:
        event = session.get(AlertEventRow, event_id)
        if event is None:
            raise NotFound("告警不存在")
        if event.version != expected_version:
            raise Conflict(f"告警版本已变化，当前版本是 {event.version}")
        return event
