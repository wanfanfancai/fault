"""07-02 Session事务与回滚｜项目例子。
输入：成功、失败回滚、提前提交后失败
预期：库存/工单分别(0,1)、(1,0)、(0,0)
先看README，预测后运行；main中的断言用于自行检查。
"""
from sqlalchemy import create_engine, String, Integer, select
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session

class Base(DeclarativeBase):
    pass

class Stock(Base):
    __tablename__ = 'lesson_stocks'
    name = mapped_column(String, primary_key=True)
    quantity = mapped_column(Integer)

class WorkOrder(Base):
    __tablename__ = 'lesson_work_orders'
    number = mapped_column(String, primary_key=True)

def experiment(fail=False, early=False):
    engine = create_engine('sqlite+pysqlite:///:memory:')
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as s:
            s.add(Stock(name='轴承', quantity=1))
            s.commit()
        with Session(engine) as s:
            try:
                s.get(Stock, '轴承').quantity -= 1
                s.flush()
                if early:
                    s.commit()
                if fail:
                    raise RuntimeError('教学注入：写工单前失败')
                s.add(WorkOrder(number='WO-001'))
                s.commit()
            except RuntimeError:
                s.rollback()
        with Session(engine) as s:
            return (s.get(Stock, '轴承').quantity, len(s.scalars(select(WorkOrder)).all()))
    finally:
        engine.dispose()

def main():
    values = (experiment(), experiment(True), experiment(True, True))
    print(values)
    assert values == ((0, 1), (1, 0), (0, 0))
if __name__ == '__main__':
    main()
