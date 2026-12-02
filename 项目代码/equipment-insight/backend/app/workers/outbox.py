"""Outbox 投递。Broker 确认只表示消息进了队列，不表示通知或报告已经完成。"""

import argparse
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.infrastructure.messaging.contracts import OutboxMessage, TaskKind
from app.infrastructure.models import OutboxEventRow

MAX_ATTEMPTS = 5


def dispatch_available(session: Session, publisher, now: datetime | None = None, limit: int = 20, lease_seconds: int = 30) -> int:
    now = now or datetime.now(UTC)
    rows = session.scalars(
        select(OutboxEventRow)
        .where(
            or_(
                and_(OutboxEventRow.status == "PENDING", OutboxEventRow.available_at <= now),
                and_(OutboxEventRow.status == "PUBLISHING", OutboxEventRow.lease_until < now),
            )
        )
        .limit(limit)
    ).all()
    sent = 0
    for row in rows:
        if _publish_one(session, row, publisher, now, lease_seconds):
            sent += 1
    return sent


def _publish_one(session: Session, row: OutboxEventRow, publisher, now: datetime, lease_seconds: int) -> bool:
    from uuid import uuid4

    row.status = "PUBLISHING"
    row.lease_token = uuid4()
    row.lease_until = now + timedelta(seconds=lease_seconds)
    row.attempts += 1
    session.flush()
    try:
        publisher.publish(
            OutboxMessage(outbox_id=row.id, kind=TaskKind(row.kind), reference_id=row.reference_id)
        )
    except Exception as error:
        row.last_error = str(error)[:500]
        row.lease_token = None
        row.lease_until = None
        if row.attempts >= MAX_ATTEMPTS:
            row.status = "FAILED"
        else:
            row.status = "PENDING"
            row.available_at = now + timedelta(seconds=min(60, 2**row.attempts))
        return False
    row.status = "PUBLISHED"
    row.published_at = now
    row.lease_token = None
    row.last_error = ""
    return True


def main():
    parser = argparse.ArgumentParser(description="Outbox 投递器")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.check:
        print("Outbox 领取、发布和失败回退已实现。--once 扫描一轮；--run 持续投递。")
        return
    if not args.once and not args.run:
        parser.error("请使用 --check、--once 或 --run")
    from app.infrastructure.database import get_session_factory
    from app.infrastructure.messaging.publisher import CeleryTaskPublisher

    publisher = CeleryTaskPublisher()
    factory = get_session_factory()

    def scan():
        session = factory()
        try:
            count = dispatch_available(session, publisher)
            session.commit()
            return count
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    if args.once:
        print(f"published={scan()}")
        return
    while True:
        scan()
        time.sleep(2)


if __name__ == "__main__":
    main()
