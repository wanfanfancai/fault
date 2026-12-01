"""案例07-01 ORM单表持久化。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from tempfile import TemporaryDirectory
from sqlalchemy import select
from teaching_core.storage import database, WorkOrder

def main():
    with TemporaryDirectory(prefix="fault-lesson-") as directory:
        path = Path(directory) / "lesson.sqlite"
        engine, sessions = database(path)
        with sessions() as session:
            session.add(WorkOrder(number="WO-001", status="待处理")); session.commit()
        engine.dispose()  # 关闭连接，不删除磁盘数据。
        reopened, sessions = database(path)
        with sessions() as session:
            order = session.scalar(select(WorkOrder).where(WorkOrder.number == "WO-001"))
            assert order is not None and order.status == "待处理"
            print("重新打开连接仍可查询：", order.number, order.status, "路径", path)
        reopened.dispose()
    print("教学临时目录已清理，未连接项目业务库。")

if __name__ == "__main__": main()
