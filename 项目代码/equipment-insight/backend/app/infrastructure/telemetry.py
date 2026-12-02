from datetime import datetime

import httpx

from app.core.config import get_settings
from app.core.errors import HistoryUnavailable
from app.domain.contracts import TelemetryPoint


class InfluxHistoryAdapter:
    """只有测点映射四项都配置后才查询。缺任何一项都不猜测 measurement。"""

    def query_window(self, device_id: str, start: datetime, end: datetime) -> list[TelemetryPoint]:
        settings = get_settings()
        missing = [
            name
            for name, value in [
                ("MES_INFLUX_URL", settings.influx_url),
                ("MES_INFLUX_TOKEN", settings.influx_token.get_secret_value()),
                ("MES_INFLUX_ORG", settings.influx_org),
                ("MES_INFLUX_BUCKET", settings.influx_bucket),
                ("MES_INFLUX_MEASUREMENT", settings.influx_measurement),
            ]
            if not str(value).strip()
        ]
        if missing:
            raise HistoryUnavailable("InfluxDB 未配置完整映射：" + "、".join(missing))
        if any(token in device_id for token in ('"', "\n", "\r", "\\")):
            raise HistoryUnavailable("设备编号含有不能进入查询的字符")
        flux = f'''
from(bucket: "{settings.influx_bucket}")
  |> range(start: {start.isoformat()}, stop: {end.isoformat()})
  |> filter(fn: (r) => r._measurement == "{settings.influx_measurement}" and r.device_id == "{device_id}")
'''
        response = httpx.post(
            settings.influx_url.rstrip("/") + "/api/v2/query",
            params={"org": settings.influx_org},
            headers={
                "Authorization": f"Token {settings.influx_token.get_secret_value()}",
                "Content-Type": "application/vnd.flux",
                "Accept": "application/csv",
            },
            content=flux,
            timeout=20,
        )
        if response.status_code >= 400:
            raise HistoryUnavailable(f"InfluxDB 查询失败：HTTP {response.status_code}")
        return _parse_annotated_csv(response.text, device_id)


def _parse_annotated_csv(body: str, device_id: str) -> list[TelemetryPoint]:
    points: list[TelemetryPoint] = []
    headers: list[str] = []
    for line in body.splitlines():
        if not line or line.startswith("#"):
            continue
        cells = [cell.strip() for cell in line.split(",")]
        if not headers:
            headers = cells
            continue
        record = dict(zip(headers, cells, strict=False))
        if record.get("_field") in {None, "", "_field"} or "_time" not in record or "_value" not in record:
            continue
        try:
            value = float(record["_value"])
        except ValueError:
            continue
        points.append(
            TelemetryPoint(
                sample_id=f"influx:{record.get('_time')}:{record.get('_field')}",
                plant_id=record.get("plant_id") or "influx",
                device_id=record.get("device_id") or device_id,
                channel=record.get("_field") or "value",
                value=value,
                unit=record.get("unit") or record.get("_field") or "raw",
                source_time=record["_time"],
                quality="GOOD",
            )
        )
    return points
