"""InfluxDB v2 历史查询；限制窗口、体积与点数，不猜测数据质量。"""

import csv
import io
import json
import time
from datetime import datetime, timedelta

import httpx
from pydantic import ValidationError

from app.core.clock import as_utc
from app.core.config import get_settings
from app.core.errors import HistoryUnavailable, RetryableDependencyError
from app.domain.contracts import TelemetryPoint

MAX_HISTORY_POINTS = 2000
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_WINDOW = timedelta(hours=1)
QUERY_DEADLINE_SECONDS = 25


class InfluxHistoryAdapter:
    def query_window(
        self, device_id: str, start: datetime, end: datetime
    ) -> list[TelemetryPoint]:
        settings = get_settings()
        required = {
            "MES_INFLUX_URL": settings.influx_url,
            "MES_INFLUX_TOKEN": settings.influx_token.get_secret_value(),
            "MES_INFLUX_ORG": settings.influx_org,
            "MES_INFLUX_BUCKET": settings.influx_bucket,
            "MES_INFLUX_MEASUREMENT": settings.influx_measurement,
        }
        missing = [name for name, value in required.items() if not str(value).strip()]
        if missing:
            raise HistoryUnavailable("InfluxDB 未配置完整映射：" + "、".join(missing))
        start, end = as_utc(start), as_utc(end)
        if end < start or end - start > MAX_WINDOW:
            raise HistoryUnavailable("历史查询时间窗口不合法或超过上限")
        if not device_id.strip():
            raise HistoryUnavailable("设备编号不能为空")
        # 使用 JSON 字符串转义，避免引号或换行破坏 Flux 条件。
        flux = (
            f"from(bucket: {json.dumps(settings.influx_bucket)})"
            f" |> range(start: time(v: {json.dumps(start.isoformat())}), stop: time(v: {json.dumps(end.isoformat())}))"
            f" |> filter(fn: (r) => r._measurement == {json.dumps(settings.influx_measurement)}"
            f" and r.device_id == {json.dumps(device_id)})"
            f" |> limit(n: {MAX_HISTORY_POINTS + 1})"
        )
        deadline = time.monotonic() + QUERY_DEADLINE_SECONDS
        try:
            with httpx.stream(
                "POST",
                settings.influx_url.rstrip("/") + "/api/v2/query",
                params={"org": settings.influx_org},
                headers={
                    "Authorization": f"Token {settings.influx_token.get_secret_value()}",
                    "Content-Type": "application/vnd.flux",
                    "Accept": "application/csv",
                },
                content=flux,
                timeout=20,
            ) as response:
                if response.status_code == 429 or response.status_code >= 500:
                    raise RetryableDependencyError(
                        f"InfluxDB 暂时不可用：HTTP {response.status_code}"
                    )
                if response.status_code >= 400:
                    raise HistoryUnavailable(
                        f"InfluxDB 查询被拒绝：HTTP {response.status_code}"
                    )
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    if time.monotonic() > deadline:
                        raise RetryableDependencyError("InfluxDB 查询超过总时间预算")
                    size += len(chunk)
                    if size > MAX_RESPONSE_BYTES:
                        raise HistoryUnavailable(
                            "历史响应超过体积上限，需要缩小窗口或聚合"
                        )
                    chunks.append(chunk)
                body = b"".join(chunks).decode("utf-8-sig")
        except httpx.TransportError as error:
            raise RetryableDependencyError(
                "InfluxDB 网络请求失败，可按策略重试"
            ) from error
        except UnicodeError as error:
            raise HistoryUnavailable("InfluxDB 返回的 CSV 不是有效 UTF-8") from error
        points = _parse_annotated_csv(body, device_id)
        if any(not (start <= as_utc(point.source_time) <= end) for point in points):
            raise HistoryUnavailable("历史响应含查询窗口之外的测点")
        return points


def _parse_annotated_csv(body: str, device_id: str) -> list[TelemetryPoint]:
    points, headers = [], None
    try:
        for cells in csv.reader(io.StringIO(body), strict=True):
            if not cells or not any(cell.strip() for cell in cells):
                continue
            if cells[0].lstrip("\ufeff").startswith("#"):
                continue
            # Annotated CSV 可包含多个结果表，每张表都可能重复或改变列顺序。
            if {"_time", "_field", "_value"}.issubset(set(cells)):
                headers = cells
                continue
            if headers is None or len(cells) != len(headers):
                raise HistoryUnavailable("历史 CSV 缺少有效表头或列数不匹配")
            record = dict(zip(headers, cells, strict=True))
            field = record.get("_field", "").strip()
            if not field or field in {"quality", "unit"}:
                continue
            if record.get("device_id") and record["device_id"] != device_id:
                raise HistoryUnavailable("历史响应包含其他设备的数据")
            try:
                value = float(record["_value"])
            except (TypeError, ValueError):
                raise HistoryUnavailable("历史测点不是有效数值") from None
            points.append(
                TelemetryPoint(
                    sample_id=f"influx:{device_id}:{record['_time']}:{field}",
                    plant_id=record.get("plant_id") or "UNKNOWN",
                    device_id=record.get("device_id") or device_id,
                    channel=field,
                    value=value,
                    unit=record.get("unit", "").strip() or "UNKNOWN",
                    source_time=record["_time"],
                    quality=record.get("quality", "").strip().upper() or "UNKNOWN",
                )
            )
            if len(points) > MAX_HISTORY_POINTS:
                raise HistoryUnavailable("历史点数超过预算，需要缩小窗口或聚合")
    except (csv.Error, ValidationError, KeyError) as error:
        raise HistoryUnavailable("历史 CSV 解析或测点校验失败") from error
    return sorted(points, key=lambda point: as_utc(point.source_time))
