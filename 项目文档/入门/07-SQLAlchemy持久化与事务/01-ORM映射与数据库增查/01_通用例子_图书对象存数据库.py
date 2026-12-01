"""07-01 ORM映射与数据库增查｜通用例子。
输入：一本id=1的图书，写入后关闭并重新打开连接
预期：仍可查到图书；临时教学文件最后清理
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from sqlalchemy import create_engine, Integer, String, select
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session

class Base(DeclarativeBase):
    pass

class Book(Base):
    __tablename__ = 'lesson_books'
    id = mapped_column(Integer, primary_key=True)
    title = mapped_column(String)

def main():
    with TemporaryDirectory(prefix='book-lesson-') as directory:
        url = 'sqlite+pysqlite:///' + str(Path(directory) / 'books.sqlite')
        engine = create_engine(url)
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(Book(id=1, title='Python入门'))
            session.commit()
        engine.dispose()
        reopened = create_engine(url)
        with Session(reopened) as session:
            book = session.scalar(select(Book).where(Book.id == 1))
            print(book.id, book.title)
            assert book.title == 'Python入门'
        reopened.dispose()
if __name__ == '__main__':
    main()
