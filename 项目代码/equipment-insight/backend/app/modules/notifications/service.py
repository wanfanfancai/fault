from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ChannelNotConfigured, NotFound
from app.infrastructure.models import NotificationDeliveryRow
from app.infrastructure.notifications import gateway_for


class NotificationService:
    def deliver(self, session: Session, delivery_id: str) -> dict:
        row = session.get(NotificationDeliveryRow, UUID(str(delivery_id)))
        if row is None:
            raise NotFound("通知记录不存在")
        if row.status in {"DELIVERED", "FAILED"}:
            return {"delivery_id": str(row.id), "status": row.status, "idempotent": True}
        row.attempts += 1
        if row.status == "UNKNOWN":
            found = gateway_for(row.channel).query_receipt(row.request_id)
            if found.get("found"):
                row.status = found.get("state", "DELIVERED")
                row.receipt = found
                return {"delivery_id": str(row.id), "status": row.status, "idempotent": True}
        try:
            receipt = gateway_for(row.channel).send(row)
        except ChannelNotConfigured as error:
            row.status = "FAILED"
            row.receipt = {"reason": "CHANNEL_NOT_CONFIGURED", "message": str(error)}
            return {"delivery_id": str(row.id), "status": row.status, "idempotent": False}
        row.receipt = receipt
        row.status = receipt.get("state", "UNKNOWN")
        return {"delivery_id": str(row.id), "status": row.status, "idempotent": False}

    def list_for_event(self, session: Session, event_id) -> list[dict]:
        from sqlalchemy import select

        rows = session.scalars(
            select(NotificationDeliveryRow).where(NotificationDeliveryRow.event_id == event_id)
        ).all()
        return [
            {
                "id": str(row.id),
                "post": row.post,
                "channel": row.channel,
                "status": row.status,
                "request_id": row.request_id,
                "receipt": row.receipt,
            }
            for row in rows
        ]
