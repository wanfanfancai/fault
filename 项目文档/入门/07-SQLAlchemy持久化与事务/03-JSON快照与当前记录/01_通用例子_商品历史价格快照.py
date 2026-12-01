"""07-03 JSON快照与当前记录｜通用例子。
输入：商品价格20时保存快照，现价再改成30
预期：历史仍20，当前30
先看README，预测后运行；main中的断言用于自行检查。
"""
import json
from sqlalchemy import create_engine, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session

class Base(DeclarativeBase):
    pass

class Product(Base):
    __tablename__ = 'lesson_products'
    id = mapped_column(Integer, primary_key=True)
    price = mapped_column(Integer)

class Snapshot(Base):
    __tablename__ = 'lesson_price_snapshots'
    id = mapped_column(Integer, primary_key=True)
    payload = mapped_column(Text)

def main():
    engine = create_engine('sqlite+pysqlite:///:memory:')
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as s:
            s.add(Product(id=1, price=20))
            s.add(Snapshot(id=1, payload=json.dumps({'price': 20})))
            s.commit()
        with Session(engine) as s:
            s.get(Product, 1).price = 30
            s.commit()
        with Session(engine) as s:
            history = json.loads(s.get(Snapshot, 1).payload)
            current = s.get(Product, 1).price
            print('历史', history, '当前', current)
            assert history['price'] == 20 and current == 30
    finally:
        engine.dispose()
if __name__ == '__main__':
    main()
