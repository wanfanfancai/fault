"""Line impact, quality hold, and energy deviation derived from one diagnosis run."""

from data.plant import DEVICES, LINES, PRODUCTION_ORDERS, device_by_id, line_by_id

VOLTAGE = 380
POWER_FACTOR = 0.85
SQRT3 = 1.73205080757
ENERGY_DEVIATION_LIMIT = 15.0


def power_kw(current):
    return round(SQRT3 * VOLTAGE * float(current) * POWER_FACTOR / 1000, 2)


def _worst(levels):
    if "严重" in levels:
        return "严重"
    if "警告" in levels:
        return "警告"
    return "正常"


def build_energy_records(sensor_data_list):
    catalog = device_by_id()
    records = []
    for row in sensor_data_list:
        device = catalog[row["device_id"]]
        actual = power_kw(row["current"])
        baseline = power_kw(device["base_current"])
        deviation = round((actual - baseline) / baseline * 100, 1) if baseline else 0.0
        records.append({
            "device_id": row["device_id"],
            "device_name": device["name"],
            "line_name": _line_name(row["device_id"]),
            "current_a": round(float(row["current"]), 2),
            "power_kw": actual,
            "baseline_kw": baseline,
            "deviation_pct": deviation,
            "status": "偏高" if deviation >= ENERGY_DEVIATION_LIMIT else "正常",
        })
    return records


def build_line_status(monitor_results):
    by_device = {item["device_id"]: item for item in monitor_results}
    utility = next(line for line in LINES if line["kind"] == "公用")
    utility_levels = [
        by_device.get(device_id, {}).get("alert_level", "正常")
        for device_id in utility["devices"]
    ]
    utility_worst = _worst(utility_levels)

    lines = []
    for line in LINES:
        own_levels = [
            by_device.get(device_id, {}).get("alert_level", "正常")
            for device_id in line["devices"]
        ]
        worst = _worst(own_levels)
        affected_by_utility = line["kind"] == "生产" and utility_worst in ("警告", "严重")
        if affected_by_utility and _rank(utility_worst) > _rank(worst):
            worst = utility_worst
        problem_devices = [
            device_id
            for device_id in line["devices"]
            if by_device.get(device_id, {}).get("alert_level") in ("警告", "严重")
        ]
        lines.append({
            "line_id": line["id"],
            "line_name": line["name"],
            "workshop": line["workshop"],
            "kind": line["kind"],
            "status": worst,
            "affected_by_utility": affected_by_utility,
            "problem_devices": problem_devices,
            "orders": [
                order["order_no"]
                for order in PRODUCTION_ORDERS
                if order["line_id"] == line["id"]
            ],
        })
    return lines


def build_quality_alerts(monitor_results):
    by_device = {item["device_id"]: item for item in monitor_results}
    utility = next(line for line in LINES if line["kind"] == "公用")
    alerts = []
    for order in PRODUCTION_ORDERS:
        line = line_by_id()[order["line_id"]]
        findings = _findings(line["devices"], by_device, "本线设备")
        findings.extend(_findings(utility["devices"], by_device, "公用工程"))
        if not findings:
            continue
        worst = _worst([item["alert_level"] for item in findings])
        if worst == "严重":
            action = "暂停该工单放行，确认设备恢复后再继续加工"
            status = "暂停放行"
        else:
            action = "加严抽检，比例 20%，抽满 3 件合格后关闭"
            status = "加严抽检"
        alerts.append({
            "production_order": order["order_no"],
            "product": order["product"],
            "quantity": order["quantity"],
            "line_id": line["id"],
            "line_name": line["name"],
            "alert_level": worst,
            "action": action,
            "detail": "；".join(
                f"{item['source']} {item['device_id']} {item['alert_level']}"
                for item in findings
            ),
            "status": status,
            "cause_devices": ",".join(item["device_id"] for item in findings),
            "inspection_items": order.get("inspection", ""),
            "sample_passed": 0,
        })
    return alerts


def _findings(device_ids, by_device, source):
    findings = []
    for device_id in device_ids:
        item = by_device.get(device_id)
        if item and item.get("alert_level") in ("警告", "严重"):
            findings.append({
                "device_id": device_id,
                "alert_level": item["alert_level"],
                "source": source,
            })
    return findings


def _line_name(device_id):
    for line in LINES:
        if device_id in line["devices"]:
            return line["name"]
    return ""


def _rank(level):
    return {"正常": 0, "警告": 1, "严重": 2}.get(level, 0)
