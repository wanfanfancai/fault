"""07-02 Session事务与回滚｜通用例子。
输入：成功、失败回滚、提前提交后失败三种实验
预期：分别余额/记录为(90,1)、(100,0)、(90,0)
先看README，预测后运行；main中的断言用于自行检查。
"""
from sqlalchemy import create_engine, String, Integer, select
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session

class Base(DeclarativeBase):
    pass

class Account(Base):
    __tablename__ = 'lesson_accounts'
    name = mapped_column(String, primary_key=True)
    balance = mapped_column(Integer)

class Transfer(Base):
    __tablename__ = 'lesson_transfers'
    id = mapped_column(Integer, primary_key=True)

def experiment(fail=False, early=False):
    engine = create_engine('sqlite+pysqlite:///:memory:')
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as s:
            s.add(Account(name='小李', balance=100))
            s.commit()
        with Session(engine) as s:
            try:
                s.get(Account, '小李').balance -= 10
                s.flush()
                if early:
                    s.commit()
                if fail:
                    raise RuntimeError('教学注入：记录转账前失败')
                s.add(Transfer(id=1))
                s.commit()
            except RuntimeError:
                s.rollback()
        with Session(engine) as s:
            return (s.get(Account, '小李').balance, len(s.scalars(select(Transfer)).all()))
    finally:
        engine.dispose()

def main():
    values = (experiment(), experiment(True), experiment(True, True))
    print(values)
    assert values == ((90, 1), (100, 0), (90, 0))
if __name__ == '__main__':
    main()
