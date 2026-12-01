"""只用调用者传入的独立SQLite文件或内存库，不读取DATABASE_URL。"""
from sqlalchemy import create_engine, String, Integer, Boolean, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class WorkOrder(Base):
    __tablename__ = "lesson_work_orders"
    number: Mapped[str] = mapped_column(String, primary_key=True)
    device_id: Mapped[str] = mapped_column(String, default="MOTOR-001")
    status: Mapped[str] = mapped_column(String, default="待处理")


class Stock(Base):
    __tablename__ = "lesson_stocks"
    name: Mapped[str] = mapped_column(String, primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)


class Recovery(Base):
    __tablename__ = "lesson_recoveries"
    device_id: Mapped[str] = mapped_column(String, primary_key=True)
    pending: Mapped[bool] = mapped_column(Boolean, default=True)


class Snapshot(Base):
    __tablename__ = "lesson_snapshots"
    run_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payload: Mapped[str] = mapped_column(Text)


def database(path=None):
    engine = create_engine("sqlite+pysqlite:///:memory:" if path is None else "sqlite+pysqlite:///" + str(path))
    Base.metadata.create_all(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)
