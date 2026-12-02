# 工业设备多Agent故障诊断系统

基于 LangGraph 的多智能体协作系统，模拟工业设备从传感器数据采集到故障诊断、维修决策、报告生成的全流程自动化。

## 架构

四个 Agent 通过 LangGraph StateGraph 编排为有向无环图流水线：

```
传感器数据 -> Monitor Agent -> Diagnose Agent -> Planner Agent -> Report Agent
              (异常检测)        (故障诊断)         (维修规划)         (工单/报告)
```

- **Monitor Agent**: 阈值检测，判定正常/警告/严重三个等级
- **Diagnose Agent**: 规则引擎 + 可选 LLM 增强，输出 5 种故障类型的概率分布
- **Planner Agent**: 决策矩阵映射维修动作，估算成本和时间
- **Report Agent**: 生成维修工单、风险报告、日报

LLM 为可选增强层（Qwen，型号 qwen-plus），未配置 Key 时自动降级为纯规则引擎。

## 技术栈

- Python 3.12
- LangGraph / LangChain — Agent 工作流编排
- FastAPI — REST API
- Vue3 + ECharts — 运维控制台
- SQLAlchemy 2.0 (async) + PostgreSQL
- Docker Compose — 容器化部署
- Loguru, Pydantic Settings

## 项目结构

```
├── agents/              # 4 个 Agent 模块
│   ├── monitor_agent.py
│   ├── diagnose_agent.py
│   ├── planner_agent.py
│   └── report_agent.py
├── graph/               # LangGraph 工作流
│   └── workflow.py
├── api/                 # FastAPI 后端
│   └── main.py
├── business/            # 产线影响、质量放行、能耗偏差
│   └── impact.py
├── data/                # 数据层
│   ├── models.py        # SQLAlchemy 模型
│   ├── plant.py         # 车间、产线、在制工单
│   ├── database.py      # 异步数据库连接
│   └── sensor_simulator.py  # 传感器模拟器 (9 台设备)
├── web/                 # Vue3 运维控制台
├── utils/               # 工具
│   ├── config.py        # Pydantic Settings 配置
│   ├── llm_client.py    # DeepSeek LLM 客户端
│   └── logger.py        # Loguru 日志
├── tests/               # 测试
├── demo.py              # 命令行演示
├── examples.py          # 使用示例
├── generate_demo_data.py
├── backup_tool.py
├── monitor.py
├── verify_project.py
├── init_db.py
├── requirements.txt
├── Dockerfile
├── compose.yaml
└── .env.example
```

## 启动

### Docker Compose

先准备 PostgreSQL。用 Compose 时数据库会随服务一起启动。

```bash
docker compose up -d --build
# 前端: http://localhost:8080
# API:  http://localhost:8000/docs
```

### 本地运行

```bash
docker compose up -d db
pip install -r requirements.txt

# 终端 1: API
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# 终端 2: 前端
cd web
npm install
npm run dev
```

本地前端地址是 http://localhost:5173 ，开发服务器会把 `/api` 转到 `http://localhost:8000`。

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/devices` | 设备列表 |
| GET | `/status` | 系统状态统计 |
| POST | `/run_diagnosis` | 触发完整诊断流程 |
| GET | `/work_orders` | 工单列表 |
| GET | `/reports` | 报告列表 |
| GET | `/sensor_logs` | 传感器日志 |
| GET | `/fault_logs` | 故障诊断日志 |

## 配置

复制 `.env.example` 为 `.env` 后修改：

```env
# DeepSeek LLM (可选，不配置则纯规则引擎)
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat

# 告警阈值
TEMP_WARNING=80.0
TEMP_CRITICAL=100.0
VIBRATION_WARNING=5.0
VIBRATION_CRITICAL=8.0
CURRENT_WARNING=150.0
CURRENT_CRITICAL=200.0
PRESSURE_WARNING=3.0
PRESSURE_CRITICAL=2.0

# 传感器模拟
SENSOR_INTERVAL=5
ANOMALY_PROBABILITY=0.15
```

## 模拟设备与故障类型

9 台模拟设备，分在机加一线、装配一线和公用工程：加工中心、输送线、空压机，以及电机 x2、风机 x2、水泵 x2。每台采集温度、振动、电流、压力。诊断之后会同时给出产线影响、在制工单的质量放行建议，以及由电流估算的能耗偏差。

维修侧再往下接五件事：计划保养按运行小时到期，更换零部件前检查备件库存，主轴异常先查冷却、气源和刀具，严重工单超时未接会升级到班长，设备恢复后要等首件合格才放行。

5 种故障模式：轴承磨损、过载运行、散热异常、润滑不足、泄漏故障。

15% 概率注入异常，参数变化模拟真实物理关联（如轴承磨损同时导致振动增大和温度升高）。

## 数据库

PostgreSQL，6 张表：`sensor_logs`、`fault_logs`、`work_orders`、`reports`、`quality_alerts`、`energy_records`。连接串写在 `DATABASE_URL`，本地默认 `postgresql+asyncpg://fault:fault@localhost:5432/industrial_fault`。

## 测试

```bash
pytest tests/ -v
```
