"""InfluxDB 入门。

一、是什么
InfluxDB 是按时间存放测点的数据库。
一条记录包含 measurement、标签、字段和时间。
本项目只向它查询告警前后的历史窗口，不在这里保存告警、通知和报告。

二、为什么使用
温度、振动这类连续测点数量大，不放进 PostgreSQL。
告警成立之后，分析才按设备编号取出一段时间的历史。
地址、令牌、组织、桶或 measurement 缺任何一项，都不能猜一个去查。
窗口里没有点，或查询失败，都不能当成设备已经正常。

三、怎么使用
下面代码里的编号就是使用顺序。
运行：python influxdb_demo.py
不需要安装 InfluxDB。内存里的桶只模拟查询接口返回的 CSV。
"""

from datetime import datetime, timedelta, timezone

# 三、怎么使用
# 1. 查询要同时具备这五项。缺一项就停止，不猜测 measurement。
REQUIRED = ("url", "token", "org", "bucket", "measurement")


def clock(text):
    return datetime.fromisoformat(text).astimezone(timezone.utc)


class HistoryUnavailable(Exception):
    """查询条件不完整、查询失败或窗口为空时使用。不表示设备正常。"""


class MemoryBucket:
    """代替 InfluxDB 里已经由采集侧写入的数据。本 demo 的查询不往桶里追加测点。"""

    def __init__(self):
        # 2. 每条历史是 measurement、device_id、field、时间和数值。
        self.rows = []

    def load(self, measurement, device_id, field, source_time, value):
        self.rows.append(
            {
                "measurement": measurement,
                "device_id": device_id,
                "field": field,
                "time": source_time,
                "value": value,
            }
        )

    def query_csv(self, bucket, measurement, device_id, start, end):
        # 3. 只返回这个桶、这个 measurement、这个设备，并且落在时间窗口内的点。
        chosen = [
            row
            for row in self.rows
            if row["measurement"] == measurement
            and row["device_id"] == device_id
            and start <= row["time"] < end
        ]
        header = "_time,_value,_field,_measurement,device_id"
        lines = ["#datatype,string,double,string,string,string", header]
        for row in chosen:
            moment = row["time"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            lines.append(f"{moment},{row['value']},{row['field']},{row['measurement']},{row['device_id']}")
        return "\n".join(lines)


def query_window(settings, bucket_store, device_id, start, end):
    # 4. 五项映射缺任何一项，都明确失败。
    missing = [name for name in REQUIRED if not str(settings.get(name, "")).strip()]
    if missing:
        raise HistoryUnavailable("InfluxDB 未配置完整映射：" + "、".join(missing))
    # 5. 设备编号会拼进 Flux。引号、换行和反斜杠不能进入查询。
    if any(token in device_id for token in ('"', "\n", "\r", "\\")):
        raise HistoryUnavailable("设备编号含有不能进入查询的字符")
    # 6. Flux 只按桶、时间范围、measurement 和 device_id 过滤。
    flux = f'''
from(bucket: "{settings["bucket"]}")
  |> range(start: {start.isoformat()}, stop: {end.isoformat()})
  |> filter(fn: (r) => r._measurement == "{settings["measurement"]}" and r.device_id == "{device_id}")
'''
    if not flux.strip().startswith("from(bucket:"):
        raise HistoryUnavailable("查询语句没有指定桶")
    try:
        # 7. 项目里这里是 POST /api/v2/query。demo 直接向内存桶取同样的 CSV。
        body = bucket_store.query_csv(settings["bucket"], settings["measurement"], device_id, start, end)
    except Exception as error:
        raise HistoryUnavailable(f"InfluxDB 查询失败：{error}") from error
    return parse_annotated_csv(body, device_id)


def parse_annotated_csv(body, device_id):
    # 8. 以 # 开头的是注释行。第一行表头之后，每一行是一个测点。
    points = []
    headers = []
    for line in body.splitlines():
        if not line or line.startswith("#"):
            continue
        cells = [cell.strip() for cell in line.split(",")]
        if not headers:
            headers = cells
            continue
        record = dict(zip(headers, cells, strict=False))
        if "_time" not in record or "_value" not in record:
            continue
        try:
            value = float(record["_value"])
        except ValueError:
            continue
        points.append(
            {
                "sample_id": f"influx:{record['_time']}:{record.get('_field')}",
                "device_id": record.get("device_id") or device_id,
                "channel": record.get("_field") or "value",
                "value": value,
                "source_time": record["_time"],
            }
        )
    return points


def expect(title, got, want):
    if got != want:
        raise SystemExit(f"失败：{title}，得到 {got}，期望 {want}")
    print(f"通过：{title} -> {got}")


def main():
    store = MemoryBucket()
    alarm_time = clock("2026-12-02T12:00:00+00:00")
    # 9. 这些点代表采集侧已经写入的历史。告警前 30 分钟到告警时刻是分析窗口。
    store.load("telemetry", "MOTOR-001", "temperature", alarm_time - timedelta(minutes=40), 70)
    store.load("telemetry", "MOTOR-001", "temperature", alarm_time - timedelta(minutes=10), 88)
    store.load("telemetry", "MOTOR-002", "temperature", alarm_time - timedelta(minutes=10), 95)
    settings = {
        "url": "http://influx.example",
        "token": "local-token",
        "org": "plant",
        "bucket": "equipment",
        "measurement": "telemetry",
    }
    start = alarm_time - timedelta(minutes=30)
    points = query_window(settings, store, "MOTOR-001", start, alarm_time)
    # 10. 窗口外的 70 度和另一台设备的 95 度都不会返回。
    expect("窗口内只有 1 个点", len(points), 1)
    expect("取回的是告警前的温度", points[0]["value"], 88.0)
    expect("通道来自字段名", points[0]["channel"], "temperature")

    # 11. 空窗口返回空列表，调用方要停止写报告，不能补一个正常结论。
    empty = query_window(settings, store, "MOTOR-001", alarm_time, alarm_time + timedelta(minutes=5))
    expect("窗口里没有点", empty, [])

    # 12. 映射不完整时拒绝查询。
    incomplete = dict(settings)
    incomplete["measurement"] = ""
    try:
        query_window(incomplete, store, "MOTOR-001", start, alarm_time)
    except HistoryUnavailable as error:
        expect("缺 measurement 时失败", "measurement" in str(error), True)
    else:
        raise SystemExit("失败：缺映射时应当停止查询")

    # 13. 危险字符不能拼进 Flux。
    try:
        query_window(settings, store, 'MOTOR-001"', start, alarm_time)
    except HistoryUnavailable as error:
        expect("设备编号含引号时失败", "不能进入查询" in str(error), True)
    else:
        raise SystemExit("失败：危险设备编号应当被拒绝")
    print("influxdb demo 全部通过")


if __name__ == "__main__":
    main()
