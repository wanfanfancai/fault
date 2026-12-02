"""未接手扫描。独立进程，不靠新测点来发现超时。"""

import argparse
import time
from datetime import UTC, datetime

from app.modules.handling.escalation import escalate_overdue


def scan() -> int:
    from app.infrastructure.database import get_session_factory

    factory = get_session_factory()
    session = factory()
    try:
        count = escalate_overdue(session, datetime.now(UTC))
        session.commit()
        return count
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(description="未接手超时升级")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if not args.once and not args.run:
        parser.error("请使用 --once 或 --run")
    if args.once:
        print(f"escalated={scan()}")
        return
    while True:
        scan()
        time.sleep(15)


if __name__ == "__main__":
    main()
