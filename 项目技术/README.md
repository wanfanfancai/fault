# 项目技术入门

每项新技术都按三部分写：是什么、为什么使用、怎么使用。怎么使用写在代码的编号注释里。

demo 都按技术名命名，对应当前 `equipment-insight` 里的用法。

| 目录 | 命令 | 对应代码 |
| --- | --- | --- |
| `outbox` | `python outbox_demo.py` | `backend/app/workers/outbox.py` |
| `celery` | `pip install -r requirements.txt` 后 `python celery_demo.py` | `backend/app/workers/celery_app.py`、`jobs.py` |
| `influxdb` | `python influxdb_demo.py` | `backend/app/infrastructure/telemetry.py` |

`outbox` 和 `influxdb` 只用标准库。`celery` 使用 Celery 5.5.1，和项目依赖相同。demo 不连接 RabbitMQ，也不连接 InfluxDB。
