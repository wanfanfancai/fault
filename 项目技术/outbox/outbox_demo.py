"""Outbox 入门。

一、是什么
Outbox 是和业务表放在同一个数据库里的发件表。
业务提交时，待发消息也写成一行，状态从 PENDING 开始。
发送程序事后读这张表，把消息交给经纪人，成功后再改成 PUBLISHED。

二、为什么使用
业务提交和发消息如果分成两步，会出现两种对不上：
库已经提交，消息却没送出去；或者消息先送出去，库后来又撤回。
发送程序中途停了，下次仍从这张表接着发。
经纪人收下只表示消息进了队列，不表示对方已经处理完，所以对方还要按消息编号去重。

三、怎么使用
下面代码里的编号就是使用顺序。
运行：python outbox_demo.py
不需要安装第三方库，数据库用内存中的 SQLite。
"""

import sqlite3
from datetime import datetime, timedelta, timezone

# 三、怎么使用
# 1. 同一条消息最多尝试 5 次，第 5 次仍失败就标成 FAILED。
MAX_ATTEMPTS = 5


def clock(text):
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")


def connect():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    # 2. 三张表分开：告警是业务事实，outbox 是待发消息，inbox 是对方已经处理过的记录。
    conn.executescript(
        """
        CREATE TABLE alarms (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE outbox (
            id INTEGER PRIMARY KEY,
            event_key TEXT NOT NULL UNIQUE,
            reference_id TEXT NOT NULL,
            status TEXT NOT NULL,
            available_at TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            lease_until TEXT,
            last_error TEXT NOT NULL DEFAULT '',
            published_at TEXT
        );
        CREATE TABLE inbox (
            message_id TEXT PRIMARY KEY,
            reference_id TEXT NOT NULL
        );
        """
    )
    return conn


class MemoryBroker:
    """只模拟项目里 publisher.publish 的两种结果：收下，或抛错。"""

    def __init__(self):
        self.queue = []
        self.fail_remaining = 0

    def publish(self, message):
        # 3. 经纪人拒绝时抛错；收下时只放进队列，不执行业务。
        if self.fail_remaining > 0:
            self.fail_remaining -= 1
            raise ConnectionError("broker down")
        self.queue.append(message)


def open_alarm(conn, alarm_id, title, now, commit):
    """告警和 outbox 在同一次提交里。commit=False 表示提交前进程停了。"""
    try:
        # 4. 先写告警，再写 outbox。两条都成功才允许提交。
        conn.execute(
            "INSERT INTO alarms (id, title, status) VALUES (?, ?, 'OPEN')",
            (alarm_id, title),
        )
        conn.execute(
            """
            INSERT INTO outbox (event_key, reference_id, status, available_at)
            VALUES (?, ?, 'PENDING', ?)
            """,
            (f"notify:{alarm_id}", alarm_id, stamp(now)),
        )
        # 5. 提交成功则两边都在；提交前停止则两边都回滚。
        if commit:
            conn.commit()
        else:
            conn.rollback()
    except Exception:
        conn.rollback()
        raise


def dispatch_available(conn, broker, now, lease_seconds=30):
    """领取到期的 PENDING，以及租约已经过期的 PUBLISHING。"""
    # 6. 未到 available_at 的行不取；租约还没过期的发送中也不取。
    rows = conn.execute(
        """
        SELECT * FROM outbox
        WHERE (status = 'PENDING' AND available_at <= ?)
           OR (status = 'PUBLISHING' AND lease_until < ?)
        ORDER BY id
        """,
        (stamp(now), stamp(now)),
    ).fetchall()
    sent = 0
    for row in rows:
        if publish_one(conn, broker, row, now, lease_seconds):
            sent += 1
    conn.commit()
    return sent


def publish_one(conn, broker, row, now, lease_seconds):
    attempts = row["attempts"] + 1
    # 7. 发送前先改成 PUBLISHING，并写上租约到期时间，避免另一个发送程序同时拿走。
    conn.execute(
        """
        UPDATE outbox
        SET status = 'PUBLISHING', attempts = ?, lease_until = ?
        WHERE id = ?
        """,
        (attempts, stamp(now + timedelta(seconds=lease_seconds)), row["id"]),
    )
    conn.commit()
    try:
        # 8. 调用经纪人。这里只传递 outbox 编号和业务编号。
        broker.publish({"outbox_id": row["id"], "reference_id": row["reference_id"]})
    except Exception as error:
        # 9. 次数未满则回到 PENDING，并把下次可发送时间往后推。
        if attempts >= MAX_ATTEMPTS:
            status = "FAILED"
            available_at = row["available_at"]
        else:
            status = "PENDING"
            delay = min(60, 2**attempts)
            available_at = stamp(now + timedelta(seconds=delay))
        # 10. 发送失败只改 outbox，不删除告警。
        conn.execute(
            """
            UPDATE outbox
            SET status = ?, available_at = ?, lease_until = NULL, last_error = ?
            WHERE id = ?
            """,
            (status, available_at, str(error), row["id"]),
        )
        conn.commit()
        return False
    # 11. 经纪人收下后标成 PUBLISHED。此时收件箱还没有记录。
    conn.execute(
        """
        UPDATE outbox
        SET status = 'PUBLISHED', published_at = ?, lease_until = NULL, last_error = ''
        WHERE id = ?
        """,
        (stamp(now), row["id"]),
    )
    conn.commit()
    return True


def worker_once(conn, broker):
    """工人按 message_id 去重。同一条消息到两次，收件箱仍只有一行。"""
    while broker.queue:
        message = broker.queue.pop(0)
        # 12. 第一次按 message_id 写入收件箱。
        conn.execute(
            "INSERT OR IGNORE INTO inbox (message_id, reference_id) VALUES (?, ?)",
            (str(message["outbox_id"]), message["reference_id"]),
        )
        # 13. 把同一条再投递一次，主键冲突时不再插入第二行。
        broker.queue.append(message)
        conn.execute(
            "INSERT OR IGNORE INTO inbox (message_id, reference_id) VALUES (?, ?)",
            (str(message["outbox_id"]), message["reference_id"]),
        )
        broker.queue.pop(0)
    conn.commit()


def alarm_count(conn):
    return conn.execute("SELECT COUNT(*) FROM alarms").fetchone()[0]


def outbox_status(conn, alarm_id):
    row = conn.execute(
        "SELECT status, attempts FROM outbox WHERE reference_id = ?",
        (alarm_id,),
    ).fetchone()
    return None if row is None else (row["status"], row["attempts"])


def expect(title, got, want):
    if got != want:
        raise SystemExit(f"失败：{title}，得到 {got}，期望 {want}")
    print(f"通过：{title} -> {got}")


def main():
    now = clock("2026-12-02T12:00:00+00:00")
    conn = connect()
    broker = MemoryBroker()

    # 14. 正常提交：告警和 outbox 同时存在，状态是 PENDING。
    open_alarm(conn, "A-1", "温度高", now, commit=True)
    expect("提交成功后告警还在", alarm_count(conn), 1)
    expect("提交成功后 outbox 待发送", outbox_status(conn, "A-1"), ("PENDING", 0))

    # 15. 提交前停止：告警和 outbox 一起消失。
    open_alarm(conn, "A-2", "提交前停机", now, commit=False)
    expect("提交前回滚后告警数不变", alarm_count(conn), 1)
    expect("提交前回滚后没有 A-2 的 outbox", outbox_status(conn, "A-2"), None)

    # 16. 经纪人拒绝：告警保留，outbox 回到 PENDING，尝试次数变成 1。
    broker.fail_remaining = 1
    sent = dispatch_available(conn, broker, now)
    expect("经纪人拒绝时本轮发出 0 条", sent, 0)
    expect("失败后告警仍在", alarm_count(conn), 1)
    expect("失败后 outbox 回到待发送并记 1 次", outbox_status(conn, "A-1"), ("PENDING", 1))

    # 17. 退避时间未到，发送程序跳过这一行。
    too_early = now + timedelta(seconds=1)
    sent = dispatch_available(conn, broker, too_early)
    expect("退避时间未到不发送", sent, 0)

    # 18. 到期后发布成功。收件箱仍为空，告警仍是 OPEN。
    ready = now + timedelta(seconds=2)
    sent = dispatch_available(conn, broker, ready)
    expect("到期后发送成功", sent, 1)
    expect("发送成功后 outbox 已发布", outbox_status(conn, "A-1")[0], "PUBLISHED")
    expect("发布时收件箱仍是空的", conn.execute("SELECT COUNT(*) FROM inbox").fetchone()[0], 0)
    expect("发布不改变告警状态", conn.execute("SELECT status FROM alarms WHERE id = 'A-1'").fetchone()[0], "OPEN")

    # 19. 工人处理重复消息，收件箱只有 1 行。
    worker_once(conn, broker)
    expect("工人处理重复消息后收件只有 1 行", conn.execute("SELECT COUNT(*) FROM inbox").fetchone()[0], 1)

    # 20. 连续失败 5 次后 outbox 变成 FAILED，告警仍然保留。
    open_alarm(conn, "A-3", "连续失败", ready, commit=True)
    broker.fail_remaining = MAX_ATTEMPTS
    moment = ready
    for _ in range(MAX_ATTEMPTS):
        dispatch_available(conn, broker, moment)
        moment = moment + timedelta(seconds=61)
    expect("超过次数后 outbox 失败", outbox_status(conn, "A-3"), ("FAILED", MAX_ATTEMPTS))
    expect("outbox 失败后告警仍保留", conn.execute("SELECT status FROM alarms WHERE id = 'A-3'").fetchone()[0], "OPEN")
    print("outbox demo 全部通过")


if __name__ == "__main__":
    main()
