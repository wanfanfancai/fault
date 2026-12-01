# ORM映射与数据库增查

## 这节学什么

学类和表、对象和行的映射，session.add、commit、select以及重新打开连接后仍可查询。

这节按技术知识点组织。先用通用场景理解机制，再换成设备诊断场景；两份代码的主学习点相同。

## 先看通用例子

- **代码：** [01_通用例子_图书对象存数据库.py](01_通用例子_图书对象存数据库.py)
- **输入：** 一本id=1的图书，写入后关闭并重新打开连接
- **预期：** 仍可查到图书；临时教学文件最后清理

先打开代码中的核心函数或节点，再看main里的输入与断言。先手算或预测，再运行，不要只看最后“通过”。

## 再看项目例子

- **代码：** [02_项目例子_维修工单存数据库.py](02_项目例子_维修工单存数据库.py)
- **输入：** 一张待处理工单写入独立SQLite后重新连接
- **预期：** 仍可查到WO-001待处理，与内存列表重启消失不同

## 两个例子怎样对应

图书对象存图书表，对应工单对象存工单表；区别只是字段，ORM增查机制相同。

## 回项目看哪里

- [data/models.py](../../../../项目代码/fault-diagnosis-agents/data/models.py)：`WorkOrder映射`。
- [data/database.py](../../../../项目代码/fault-diagnosis-agents/data/database.py)：`Base与session工厂`。
- [api/main.py](../../../../项目代码/fault-diagnosis-agents/api/main.py)：`工单增查`。

## 动手练习

先漏掉commit再重新连接，观察对象加入session与正式保存的区别。

## 本节边界

教学使用临时SQLite及同步Session，工程是PostgreSQL与AsyncSession；没有连接工程业务库。

## 怎么运行

在本目录执行：

```powershell
python -B -X utf8 "01_通用例子_图书对象存数据库.py"
python -B -X utf8 "02_项目例子_维修工单存数据库.py"
```

[返回主题导航](../README.md)
