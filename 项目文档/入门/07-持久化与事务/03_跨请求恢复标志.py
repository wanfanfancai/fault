"""案例07-03 跨请求恢复标志。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.storage import database, WorkOrder, Recovery
from teaching_core.simulator import BASE, generate_batch
from teaching_core.rules import monitor

def complete_request(sessions):
    with sessions() as session:
        order = session.get(WorkOrder, "WO-001")
        assert order.status == "进行中"
        order.status = "已完成"
        session.add(Recovery(device_id="MOTOR-001", pending=True))
        session.commit()

def diagnose_request(sessions, fail=False):
    with sessions() as session:
        try:
            recovery = session.get(Recovery, "MOTOR-001")
            ids = (recovery.device_id,) if recovery and recovery.pending else ()
            reading = generate_batch([BASE], seed=42, probability=1, recovered=ids)[0]
            if recovery: recovery.pending = False
            session.flush()
            if fail: raise RuntimeError("教学注入：结算失败")
            session.commit()
            return reading
        except RuntimeError:
            session.rollback()
            return None

def main():
    engine, sessions = database()
    try:
        with sessions() as session:
            session.add(WorkOrder(number="WO-001", status="进行中")); session.commit()
        complete_request(sessions)
        assert diagnose_request(sessions, fail=True) is None
        with sessions() as session: assert session.get(Recovery, "MOTOR-001").pending
        first = diagnose_request(sessions)
        assert monitor(first)["alert_level"] == "正常"
        with sessions() as session: assert not session.get(Recovery, "MOTOR-001").pending
        second = diagnose_request(sessions)
        assert monitor(second)["alert_level"] != "正常"
        print("恢复只消费一次：", first, "下一轮普通注入：", second, sep="\n")
    finally: engine.dispose()

if __name__ == "__main__": main()
