"""案例07-04 逐轮快照与当前状态。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

import json
from teaching_core.storage import database, WorkOrder, Snapshot

def main():
    engine, sessions = database()
    try:
        with sessions() as session:
            order = WorkOrder(number="WO-001", status="待处理")
            session.add(order)
            session.add(Snapshot(run_id=1, payload=json.dumps({"number": "WO-001", "status": order.status}, ensure_ascii=False)))
            session.commit()
        with sessions() as session:
            current = session.get(WorkOrder, "WO-001")
            current.status = "进行中"; session.commit()
            current.status = "已完成"; session.commit()
        with sessions() as session:
            history = json.loads(session.get(Snapshot, 1).payload)
            current = session.get(WorkOrder, "WO-001")
            print("历史快照", history, "当前状态", current.status)
            assert history["status"] == "待处理" and current.status == "已完成"
    finally: engine.dispose()

if __name__ == "__main__": main()
