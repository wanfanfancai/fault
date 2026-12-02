"""Celery 入门。

一、是什么
Celery 是任务工人。调用方把任务名和少量参数交给经纪人，工人从队列取出后执行函数。
本项目的经纪人是 RabbitMQ。本 demo 用内存经纪人，任务在本进程里执行。

二、为什么使用
写告警的请求不能等着通知送达，也不能等着分析报告写完。
通知和分析要各自排队、各自重试。
Celery 只负责把任务送出去并执行。告警、收件和报告仍写在业务数据库里。
相同的 task_id 不会自动让业务只做一次，去重要写在任务函数里。

三、怎么使用
下面代码里的编号就是使用顺序。
运行：python celery_demo.py
依赖：pip install -r requirements.txt
"""

import sqlite3

from celery import Celery
from kombu import Queue

# 三、怎么使用
# 1. 两条队列和两个任务名，与项目里的 notifications、analysis 对应。
NOTIFICATION_QUEUE = "notifications"
ANALYSIS_QUEUE = "analysis"
NOTIFICATION_TASK = "demo.notifications.deliver"
ANALYSIS_TASK = "demo.analysis.run"

# 2. 建立 Celery 应用。memory 经纪人只给本 demo 使用，项目里用的是 RabbitMQ。
app = Celery("celery_demo", broker="memory://")
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # 3. 不把业务结果放进 Celery 的结果库。告警和收件写在自己的数据库里。
    task_ignore_result=True,
    # 4. 任务在本进程立刻执行，这样不启动 RabbitMQ 也能看到任务函数。
    task_always_eager=True,
    task_eager_propagates=True,
    # 5. 队列声明为持久队列，任务按名字路由到固定队列。
    task_queues=(
        Queue(NOTIFICATION_QUEUE, durable=True),
        Queue(ANALYSIS_QUEUE, durable=True),
    ),
    task_routes={
        NOTIFICATION_TASK: {"queue": NOTIFICATION_QUEUE},
        ANALYSIS_TASK: {"queue": ANALYSIS_QUEUE},
    },
    # 6. 工人一次只拿 1 条；处理完再确认；失联后不靠这个开关无限重投。
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=False,
    broker_transport_options={"confirm_publish": True},
)

# 7. 业务库和 Celery 分开。告警先存在，任务失败也不能把告警删掉。
db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE alarms (id TEXT PRIMARY KEY, status TEXT NOT NULL)")
db.execute("CREATE TABLE receipts (delivery_id TEXT PRIMARY KEY, state TEXT NOT NULL)")
db.execute("INSERT INTO alarms (id, status) VALUES ('ALARM-1', 'OPEN')")
db.commit()


@app.task(name=NOTIFICATION_TASK)
def deliver_notification(delivery_id):
    # 8. 相同 delivery_id 已经有收件时直接返回，不再插入第二行。
    existing = db.execute(
        "SELECT state FROM receipts WHERE delivery_id = ?",
        (delivery_id,),
    ).fetchone()
    if existing is not None:
        return existing[0]
    # 9. 第一次送达才写收件。去重靠这张表，不靠 Celery 的 task_id。
    db.execute(
        "INSERT INTO receipts (delivery_id, state) VALUES (?, 'DELIVERED')",
        (delivery_id,),
    )
    db.commit()
    return "DELIVERED"


@app.task(name=ANALYSIS_TASK)
def analyze_event(run_id):
    # 10. 历史不存在时抛错。抛错只结束这次分析，不修改告警状态。
    if run_id == "missing-history":
        raise RuntimeError("历史窗口不存在")
    return "REPORT_READY"


def expect(title, got, want):
    if got != want:
        raise SystemExit(f"失败：{title}，得到 {got}，期望 {want}")
    print(f"通过：{title} -> {got}")


def main():
    # 11. 核对路由和项目里采用的工人配置。
    notify_route = app.conf.task_routes[NOTIFICATION_TASK]["queue"]
    analysis_route = app.conf.task_routes[ANALYSIS_TASK]["queue"]
    expect("通知任务进入 notifications", notify_route, NOTIFICATION_QUEUE)
    expect("分析任务进入 analysis", analysis_route, ANALYSIS_QUEUE)
    expect("不保存 Celery 结果", app.conf.task_ignore_result, True)
    expect("工人一次只预取 1 条", app.conf.worker_prefetch_multiplier, 1)
    expect("处理完再确认", app.conf.task_acks_late, True)
    expect("工人失联不自动无限重投", app.conf.task_reject_on_worker_lost, False)

    # 12. 项目里用 send_task 把任务名交给 RabbitMQ。
    #     这里用 apply 执行同一个任务函数，这样不连接 RabbitMQ 也能看到结果。
    #     结果看收件表，不从 Celery 的结果库里取。
    deliver_notification.apply(kwargs={"delivery_id": "D-1"}, task_id="outbox-1", throw=True)
    deliver_notification.apply(kwargs={"delivery_id": "D-1"}, task_id="outbox-1", throw=True)
    # 13. 第二次由收件表挡住，所以表里只有 1 行，状态是 DELIVERED。
    expect(
        "相同 task_id 再次执行后收件只有 1 行",
        db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0],
        1,
    )
    expect(
        "收件状态是已送达",
        db.execute("SELECT state FROM receipts WHERE delivery_id = 'D-1'").fetchone()[0],
        "DELIVERED",
    )

    # 14. 分析任务失败后，告警保持 OPEN。
    try:
        analyze_event.apply(kwargs={"run_id": "missing-history"}, task_id="outbox-2", throw=True)
    except RuntimeError as error:
        expect("分析失败给出明确错误", str(error), "历史窗口不存在")
    else:
        raise SystemExit("失败：分析任务应当抛错")
    expect(
        "分析失败后告警仍是 OPEN",
        db.execute("SELECT status FROM alarms WHERE id = 'ALARM-1'").fetchone()[0],
        "OPEN",
    )
    print("celery demo 全部通过")


if __name__ == "__main__":
    main()
