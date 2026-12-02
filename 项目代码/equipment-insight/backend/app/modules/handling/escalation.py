"""未接手超时只再通知一次。不改告警状态，也不派工。"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import as_utc
from app.infrastructure.models import AlertEventRow, NotificationDeliveryRow, OutboxEventRow


def escalate_overdue(session: Session, now: datetime) -> int:
    events = session.scalars(select(AlertEventRow).where(AlertEventRow.status == "OPEN")).all()
    created = 0
    for event in events:
        rule = (event.evidence or {}).get("rule") or {}
        seconds = rule.get("acknowledge_seconds")
        if not seconds:
            continue
        if as_utc(now) < as_utc(event.created_at) + timedelta(seconds=int(seconds)):
            continue
        key = f"escalate:{event.id}:ack"
        if session.scalar(
            select(NotificationDeliveryRow.id).where(NotificationDeliveryRow.delivery_key == key)
        ):
            continue
        post = str(rule.get("escalation_post") or "").strip()
        if not post:
            if (event.evidence or {}).get("escalation_gap") != "NO_POST":
                event.evidence = {**(event.evidence or {}), "escalation_gap": "NO_POST"}
                event.version += 1
            continue
        delivery = NotificationDeliveryRow(
            delivery_key=key,
            event_id=event.id,
            post=post,
            channel="inbox",
            address="",
            request_id=key,
            status="PENDING",
            receipt={"reason": "ACK_TIMEOUT"},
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
        event.evidence = {**(event.evidence or {}), "escalation": "NOTIFIED", "escalation_gap": None}
        event.version += 1
        created += 1
    return created
