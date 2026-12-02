# 设备智察 Equipment Insight

工业设备实时监测、告警与智能辅助分析系统。

当前已经接通规则管理、HTTP 测点接入、规则监测、告警与 Outbox、站内通知、分析状态和人员关闭。现场订阅、InfluxDB、短信或企业消息、生产身份认证还没有接上。这些依赖缺配置时接口明确失败，不返回伪造的送达或报告。数据库要先执行迁移，API 启动本身不建表。

## 系统范围

- Python 持续接收 IoT 实时数据，完成规则监测与报警。
- InfluxDB 是外部连续历史来源，按事件时间窗口补充分析证据。
- 后台提供报警规则管理、报警记录管理、智能研判报告。
- 告警与通知、分析的 Outbox 事件同事务保存；RabbitMQ 分发，Celery Worker 执行。
- Agent 异步生成有证据的原因假设、排查建议与报告，不改变基础告警规则。
- 人员接手、提交实际处理反馈，系统校验新测点恢复与关闭条件。
- 本版不包含自动维修、备件库存、派工、自动质量放行或 PLC 控制。

## 项目模块

| 中文名称 | 包名 | 核心职责 |
| --- | --- | --- |
| 设备接入 | telemetry | IoT 接入、标准化、可靠接收 |
| 运行监测 | monitoring | 比对、生效时段、连续条件、沉默与恢复 |
| 告警中心 | alerting | 报警规则管理、报警记录管理 |
| 消息通知 | notifications | 责任人、发送、回执、重试、升级 |
| 智能研判 | analysis | 证据收集、诊断、校验、报告 |
| 设备知识 | knowledge | 手册、规程与审核案例检索 |
| 处置跟踪 | handling | 人员接手、处理反馈、复评与关闭 |

## 目录

```text
equipment-insight/
  backend/
    app/
      api/                 HTTP 契约与路由
      core/                独立配置与异常
      domain/              跨模块数据契约和端口
      modules/             七个业务模块
      infrastructure/      数据库、迁移、消息、外部适配
      workers/             Celery 定义、任务与 Outbox 入口
    tests/                 无需 Broker 的架构契约测试
    alembic.ini
  front/                     Vue 3 页面骨架
  compose.yaml             独立数据库、RabbitMQ、API、前端及可选 Worker
  ARCHITECTURE.md           边界与数据流
  CURSOR_HANDOFF.md         建议从此处开始实施
```

## 本地启动

Python 3.12、Node.js 22 是建议开发基线。使用新虚拟环境，不与旧项目依赖混装。

在 backend 目录：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

API 文档：[http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)。启动不连接数据库、不运行迁移、不导入旧项目。

在 front 目录：

```powershell
npm ci
npm run dev
```

前端：[http://127.0.0.1:5180](http://127.0.0.1:5180)。页面只显示接口真实返回的规则、告警和报告。没有报告时列表为空，不补示例。

## Docker 启动

在项目根目录执行；默认配置仅用于本机开发。

```powershell
Copy-Item .env.example .env
docker compose up -d --build
# 业务完成后才启用实际任务消费；当前任务会明确抛出 FeaturePending。
docker compose --profile workers up -d --build
```

端口：前端 5180、API 8001、PostgreSQL 15432、AMQP 5673、RabbitMQ 管理页 15673。默认仅绑定本机，数据库名 equipment_insight，与旧项目隔离。

默认开发密码不是生产配置。模型密钥、渠道凭证与真实 IoT 地址由部署环境注入。Broker 与数据库密码若包含 URL 特殊字符，连接串需要正确编码。

## 测试与架构自检

在 backend 目录：

```powershell
python -m pytest tests/test_architecture.py -q
python -m app.modules.monitoring.runner --check
python -m app.workers.outbox --check
```

`python -m app.modules.monitoring.runner --check` 只确认进程边界，不连接现场。测点发到 `POST /api/v1/telemetry`。`python -m app.workers.outbox --once` 把待发记录交给 Broker；Broker 没启动时这一步会失败并留下待发记录。

## 数据模型与迁移

初始迁移是 `20261202_0001`。只对新库执行 `alembic upgrade head`。API 启动不调用 create_all。

只对新库使用此迁移环境，不要拿空目标元数据对旧库做自动迁移。API 启动不得隐式 create_all，也不要复制旧项目启动时拼接 ALTER TABLE 的方式。

## 当前与旧项目的关系

旧项目 ../fault-diagnosis-agents 保留供参考。不要直接复制其模拟恢复采样、自动维修结算、五种故障分数当概率等行为进入新业务。

已有《数据异常报警处理和通知流程设计.drawio》用于继承阈值、生效时段、持续条件、沉默周期和责任人匹配思路；原老人、床位、护理员关系不属于本项目。

三张图和新版逐字稿位于 ../../项目文档。图中旧文件名可能保留“处置编排”，范围以图内定位和本 README 为准。
