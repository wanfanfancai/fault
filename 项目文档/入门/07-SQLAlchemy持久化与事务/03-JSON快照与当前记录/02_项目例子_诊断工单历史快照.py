"""07-03 JSON快照与当前记录｜项目例子。
输入：当轮工单待处理时存trace，之后把当前工单开始并完成
预期：trace仍待处理，当前工单已完成
先看README，预测后运行；main中的断言用于自行检查。
"""
import json
from sqlalchemy import create_engine, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session

class Base(DeclarativeBase):
    pass

class WorkOrder(Base):
    __tablename__ = 'lesson_work_orders'
    number = mapped_column(String, primary_key=True)
    status = mapped_column(String)

class WorkflowRun(Base):
    __tablename__ = 'lesson_workflow_runs'
    id = mapped_column(Integer, primary_key=True)
    trace = mapped_column(Text)

def main():
    engine = create_engine('sqlite+pysqlite:///:memory:')
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as s:
            s.add(WorkOrder(number='WO-001', status='待处理'))
            s.add(WorkflowRun(id=1, trace=json.dumps({'number': 'WO-001', 'status': '待处理'}, ensure_ascii=False)))
            s.commit()
        with Session(engine) as s:
            order = s.get(WorkOrder, 'WO-001')
            order.status = '进行中'
            s.commit()
            order.status = '已完成'
            s.commit()
        with Session(engine) as s:
            history = json.loads(s.get(WorkflowRun, 1).trace)
            current = s.get(WorkOrder, 'WO-001').status
            print('当轮', history, '现在', current)
            assert history['status'] == '待处理' and current == '已完成'
    finally:
        engine.dispose()
if __name__ == '__main__':
    main()
