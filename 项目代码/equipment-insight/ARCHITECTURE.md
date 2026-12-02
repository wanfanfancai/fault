# 设备智察架构边界

## 一条主链，两条独立后台路径

```text
IoT → 遥测接入 → 数据质量与规则监测 → 告警事务
                                     ├─ 通知记录 + NOTIFY Outbox
                                     └─ 分析运行 + AGENT_ANALYSIS Outbox
Outbox 投递器 → Celery apply_async → RabbitMQ
                                     ├─ notifications → 通知 Worker
                                     └─ analysis → Agent Worker → LangGraph
```

InfluxDB 是历史来源，不是每次监测必须等待的前置步骤。触发证据随告警保存；历史未齐时限次补查或明确分析证据不足。

## 分层规则

- API 只处理身份、参数、响应与应用服务调用，不堆积监测算法、SQL 或提示词。
- modules 拥有业务规则；domain/contracts.py 定义跨边界契约；domain/ports.py 定义外部能力。
- infrastructure 实现数据库、Broker、历史查询、知识、模型与消息渠道适配。
- workers 只接收稳定的小引用，调用应用服务并记录执行结果，不传完整历史数据和 ORM Session。
- 实时监测不依赖 LLM 或 Celery，不能把全部原始测点送入业务任务队列。
- shared state 字段不能与 LangGraph 节点同名；报告载荷采用 report_payload。

## 三种状态不要混淆

1. 告警状态：发生、接手、处理中、恢复、关闭。
2. 消息状态：待发、已提交、送达、失败、结果未知。
3. 分析状态：排队、运行、报告完成、待核实、失败。

报告成功不能关闭告警。通知送达不能代表人员已接手。关闭须确认处理记录、维修后真实新数据、稳定恢复条件及授权。

## 数据模型骨架

| 表 | 用途 | 仍待补齐 |
| --- | --- | --- |
| alert_rules | 规则与版本 | 索引、作用域、字段约束、审计 |
| alert_events | 正式事件与触发证据 | 活动唯一约束、源时间、状态迁移与恢复 |
| outbox_events | 本地待发意图 | 领取令牌、租约、available_at、确认和对账 |
| notification_deliveries | 发送及回执 | 接收人、渠道、请求号、重试与升级 |
| analysis_runs | 分析运行账本 | 输入版本、模型/提示词版本、预算和状态 |
| analysis_reports | 分析报告 | 引用、事实/假设分离、更新关系 |
| processing_records | 人工反馈 | 身份来源、附件校验、关闭引用和审计 |

这些表名是新项目目标模型，不代表表已建立。运行监测的窗口、计数、沉默和处理水位通过 MonitoringStateStore 接口实现。是否沿用 Redis，需要在原子性、重建与故障行为明确后决定；业务事实始终以 PostgreSQL 为准。

## 可靠性边界

告警与 Outbox 同一本地事务。投递器在事务外等待 Broker 确认，再记录发布状态；确认丢失时可能补发，消费者必须业务幂等。相同 Celery task_id 不会自动防止重复发送或重复分析。

Celery 担任执行框架，RabbitMQ 担任 Broker，二者不互换。当前关闭 worker-lost 自动拒收重投；幂等和执行账本完成后再设计并验证接管，不能靠配置宣称恰好一次。

现有 API 业务端点全部显式 501，readiness 显式 503。鉴权尚未实现，不能把骨架暴露为生产服务。登录身份、岗位与厂区权限需在业务持久化前补齐。

## 外部依赖

- IoT：协议、质量、设备映射、时间、离线保留与重投契约。
- InfluxDB：先确认版本和数据结构，再选择客户端与查询语言。
- 消息渠道：短信、企业消息或站内信，实现回执和原请求查询能力。
- 模型：统一 MES_LLM_* 配置；只读证据工具和结构校验，不开放任意 SQL。
- 部署：API、监测、Outbox、两类 Worker 独立进程；容量、告警延迟、恢复时间由实测验收。
