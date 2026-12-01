"""07-01 ORM映射与数据库增查｜项目例子。
输入：一张待处理工单写入独立SQLite后重新连接
预期：仍可查到WO-001待处理，与内存列表重启消失不同
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from sqlalchemy import create_engine, String, select
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session

class Base(DeclarativeBase):
    pass

class WorkOrder(Base):
    __tablename__ = 'lesson_work_orders'
    number = mapped_column(String, primary_key=True)
    status = mapped_column(String)

def main():
    with TemporaryDirectory(prefix='order-lesson-') as directory:
        url = 'sqlite+pysqlite:///' + str(Path(directory) / 'orders.sqlite')
        engine = create_engine(url)
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(WorkOrder(number='WO-001', status='待处理'))
            session.commit()
        engine.dispose()
        reopened = create_engine(url)
        with Session(reopened) as session:
            order = session.scalar(select(WorkOrder).where(WorkOrder.number == 'WO-001'))
            print(order.number, order.status)
            assert order.status == '待处理'
        reopened.dispose()
if __name__ == '__main__':
    main()
