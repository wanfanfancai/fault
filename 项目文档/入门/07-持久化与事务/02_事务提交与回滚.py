"""案例07-02 事务提交与回滚。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from sqlalchemy import select
from teaching_core.storage import database, Stock, WorkOrder

def experiment(fail=False, early_commit=False):
    engine, sessions = database()  # 每个实验独立内存库。
    try:
        with sessions() as session:
            session.add(Stock(name="轴承", quantity=1)); session.commit()
        with sessions() as session:
            try:
                session.get(Stock, "轴承").quantity -= 1
                session.flush()  # 已发SQL，但尚未提交事务。
                if early_commit: session.commit()  # 故意示范错误的提前提交。
                if fail: raise RuntimeError("教学注入：创建工单前失败")
                session.add(WorkOrder(number="WO-001")); session.commit()
            except RuntimeError:
                session.rollback()
        with sessions() as fresh:
            stock = fresh.get(Stock, "轴承").quantity
            count = len(fresh.scalars(select(WorkOrder)).all())
            return stock, count
    finally: engine.dispose()

def main():
    success, rolled_back, broken = experiment(), experiment(fail=True), experiment(fail=True, early_commit=True)
    print("成功：", success, "完整回滚：", rolled_back, "提前commit无法撤回：", broken)
    assert success == (0, 1)
    assert rolled_back == (1, 0)
    assert broken == (0, 0)
    # 本例验证原子性，不是并发抢库存测试。

if __name__ == "__main__": main()
