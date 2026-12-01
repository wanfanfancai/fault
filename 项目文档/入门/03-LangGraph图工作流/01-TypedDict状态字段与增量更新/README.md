# TypedDict状态字段与增量更新

## 这节学什么

学State里声明哪些字段、节点怎样只返回本次更新、旧字段怎样保留。TypedDict不是运行时业务校验器；LangGraph用状态结构决定保留哪些通道。

这节按技术知识点组织。先用通用场景理解机制，再换成设备诊断场景；两份代码的主学习点相同。

## 先看通用例子

- **代码：** [01_通用例子_成绩共享状态字段.py](01_通用例子_成绩共享状态字段.py)
- **输入：** 初始状态只有score=80，节点增量返回passed及未声明temporary
- **预期：** score保留、passed新增、temporary不在终态

先打开代码中的核心函数或节点，再看main里的输入与断言。先手算或预测，再运行，不要只看最后“通过”。

## 再看项目例子

- **代码：** [02_项目例子_监控共享状态字段.py](02_项目例子_监控共享状态字段.py)
- **输入：** WARNING读数与hours=1
- **预期：** 读数保留，新增警告结果，hours更新为1.5；未声明字段丢弃

## 两个例子怎样对应

学生分数与passed结果，对应传感器输入与monitor_result。未声明字段被忽略，对应项目早期库存/小时结果没有声明而丢失的问题。

## 回项目看哪里

- [graph/workflow.py](../../../../项目代码/fault-diagnosis-agents/graph/workflow.py)：`WorkflowState；_monitor_node；_settle_node`。

## 动手练习

把temporary或forgotten_field补进State，再调整断言观察它是否能返回；解释“节点return过”为什么不等于“最终一定拿得到”。

## 本节边界

hours+0.5只用于观察字段更新；真实项目小时按两次结算经过时间计算，不是每次点击固定加0.5。

## 怎么运行

在本目录执行：

```powershell
python -B -X utf8 "01_通用例子_成绩共享状态字段.py"
python -B -X utf8 "02_项目例子_监控共享状态字段.py"
```

[返回主题导航](../README.md)
