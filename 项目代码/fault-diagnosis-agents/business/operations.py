"""Planned maintenance, spare stock, spindle checks, andon, and first-piece release."""

import uuid
from datetime import date, datetime, timedelta

from business.impact import build_energy_records, build_line_status, build_quality_alerts
from utils.config import settings
from data.plant import (
    CREWS,
    DEVICES,
    INSPECTOR,
    LINES,
    PRODUCTION_ORDERS,
    STOREKEEPER,
    SUPERVISORS,
    device_by_id,
    line_for_device,
)

OPEN_QUALITY = {"待处理", "暂停放行", "加严抽检", "待首件"}
STOCK_FAULTS = {"轴承磨损", "泄漏故障"}
RUNNING_LIMITS = {
    "立即停机": timedelta(hours=8),
    "更换零部件": timedelta(hours=12),
}
TOOL_ACTION = "先核查刀具、刀柄和锥孔"
RETEST_ACTION = "先复测传感器"
REPEAT_WINDOW = timedelta(days=7)
CALIBRATION_CHANNELS = ("温度", "振动", "压力")
CALIBRATION_DEFAULT = date(2027, 2, 28)
CALIBRATION_OVERRIDES = {
    ("CNC-001", "振动"): date(2026, 11, 15),
    ("PUMP-002", "压力"): date(2026, 11, 1),
    ("FAN-001", "温度"): date(2026, 12, 5),
}
CALIBRATION_SOON_DAYS = 14
CALIBRATION_INTERVAL_DAYS = 90
PRIORITY_UP = {"低": "中", "中": "高", "高": "紧急"}


def assignee_for(device_id):
    return CREWS.get(device_id, "技师-李工")


def prepare_fault_orders(work_orders, monitor_results, energy_records, stocks, calibrations=None):
    """Assign crews, gate the spindle and overdue sensors, then reserve parts."""
    orders = [dict(order) for order in work_orders]
    for order in orders:
        order["order_kind"] = order.get("order_kind") or "故障"
        order["assigned_to"] = assignee_for(order["device_id"])
        order.setdefault("check_stage", None)
        order.setdefault("spare_note", None)
        order.setdefault("escalation", None)
        order.setdefault("part_name", None)
        order.setdefault("resume_action", None)
    orders = apply_spindle_gate(orders, monitor_results, energy_records)
    apply_calibration_gate(orders, monitor_results, calibrations)
    apply_spares(orders, stocks)
    return orders


def split_open_faults(orders, open_fault_orders):
    """Keep one open fault order per device. Later rounds annotate it."""
    fresh = []
    follow_ups = []
    open_fault_orders = open_fault_orders or {}
    for order in orders:
        number = open_fault_orders.get(order.get("device_id"))
        if not number:
            fresh.append(order)
            continue
        fault = order.get("fault_type") or "原故障"
        follow_ups.append({
            "order_number": number,
            "device_id": order.get("device_id"),
            "fault_type": fault,
            "note": f"本轮仍诊断为{fault}，沿用未关闭工单 {number}",
        })
    return fresh, follow_ups


def apply_calibration_gate(orders, monitor_results, calibrations):
    """An overdue channel that just crossed its threshold is retested before repair."""
    overdue = {}
    for item in calibrations or []:
        if item.get("state") == "超期":
            overdue.setdefault(item["device_id"], set()).add(item["channel"])
    readings = {item.get("device_id"): item for item in monitor_results or []}
    for order in orders:
        channels = overdue.get(order.get("device_id"))
        if not channels or order.get("check_stage") in ("待核查刀具", "待复测"):
            continue
        if (order.get("order_kind") or "故障") != "故障":
            continue
        anomalies = readings.get(order.get("device_id"), {}).get("anomalies") or []
        hit = []
        for anomaly in anomalies:
            name = anomaly.get("parameter") if isinstance(anomaly, dict) else anomaly
            if name in channels:
                hit.append(name)
        if not hit:
            continue
        order["resume_action"] = order.get("maintenance_action")
        order["maintenance_action"] = RETEST_ACTION
        order["check_stage"] = "待复测"
        order["assigned_to"] = INSPECTOR
        order["spare_note"] = None
        order["part_name"] = None
        names = "、".join(hit)
        order["description"] = (
            (order.get("description") or "").rstrip()
            + f"\n{names}传感器超期，先复测，结论仅供参考。复测确认异常后再执行原措施。"
        ).strip()
    return orders


def apply_spindle_gate(work_orders, monitor_results, energy_records):
    levels = {item["device_id"]: item.get("alert_level", "正常") for item in monitor_results}
    spindle_level = levels.get("CNC-001", "正常")
    if spindle_level not in ("警告", "严重"):
        return work_orders

    order = next((item for item in work_orders if item["device_id"] == "CNC-001"), None)
    if order is None:
        order = _blank_order("CNC-001", spindle_level)
        work_orders.append(order)

    pump_level = _worst(levels.get("PUMP-001", "正常"), levels.get("PUMP-002", "正常"))
    if pump_level in ("警告", "严重"):
        _rewrite_spindle(
            order,
            fault_type="冷却中断",
            action="24小时内检修",
            stage="冷却",
            assigned="技师-李工",
            priority="紧急" if pump_level == "严重" else "高",
            text="主轴异常时冷却水已经异常。先查冷却中断和热伸长，本轮不更换主轴轴承。",
        )
        return work_orders

    compressor_level = levels.get("COMP-001", "正常")
    compressor_energy = any(
        item["device_id"] == "COMP-001" and item.get("status") == "偏高"
        for item in energy_records
    )
    if compressor_level in ("警告", "严重") or compressor_energy:
        reason = "空压机告警" if compressor_level in ("警告", "严重") else "空压机能耗偏高"
        _rewrite_spindle(
            order,
            fault_type="气源异常",
            action="24小时内检修",
            stage="气源",
            assigned="技师-李工",
            priority="紧急" if compressor_level == "严重" else "高",
            text=f"主轴异常时气源异常（{reason}）。先查干燥和排水，本轮不更换主轴轴承。",
        )
        return work_orders

    _rewrite_spindle(
        order,
        fault_type=order.get("fault_type") or "主轴核查",
        action=TOOL_ACTION,
        stage="待核查刀具",
        assigned="高级技师-张工",
        priority="紧急" if spindle_level == "严重" else "高",
        text="冷却和气源本轮正常。张工先确认刀具、刀柄和锥孔，确认正常后才判断是否更换主轴轴承。",
    )
    return work_orders


def apply_spares(orders, stocks):
    for order in orders:
        if order.get("check_stage") in ("待核查刀具", "待复测"):
            continue
        if not _needs_stock(order):
            continue
        stock = _match_stock(order, stocks)
        if stock is None:
            continue
        order["part_name"] = stock["part_name"]
        if stock["stock"] > 0:
            stock["stock"] -= 1
            order["spare_note"] = "已预留 1 件"
        else:
            order["resume_action"] = order.get("maintenance_action")
            order["maintenance_action"] = "停机待料"
            order["assigned_to"] = STOREKEEPER
            order["spare_note"] = f"没有库存，采购 {stock['lead_days']} 天"
    return orders


def build_pm_orders(meters, open_pm_devices, now=None):
    """Advance each meter by elapsed hours and open an order when it is due."""
    now = now or datetime.utcnow()
    created = []
    for meter in meters:
        updated = meter.get("updated_at")
        elapsed = 0.0 if updated is None else max(0.0, (now - _naive(updated)).total_seconds() / 3600)
        meter["hours"] = round(float(meter["hours"]) + elapsed, 1)
        meter["updated_at"] = now
        if meter["device_id"] in open_pm_devices:
            continue
        remaining = meter["interval_hours"] - meter["hours"]
        if remaining > meter["interval_hours"] * 0.1:
            continue
        overdue = remaining <= 0
        action = "保养超期" if overdue else "保养预警"
        priority = "高" if overdue else "中"
        text = (
            f"{_device_name(meter['device_id'])}{meter['task']}。"
            f"周期 {meter['interval_hours']} 小时，已运行 {meter['hours']} 小时，"
            f"剩余 {round(remaining, 1)} 小时。"
        )
        if meter["device_id"] == "COMP-001" and overdue:
            action = "降载运行"
            text += "油分芯已超期，空压机降载运行。两条产线先不因此暂停放行。"
        created.append({
            "order_number": _order_number("PM", meter["device_id"], now),
            "device_id": meter["device_id"],
            "timestamp": now,
            "fault_type": meter["task"],
            "maintenance_action": action,
            "priority": priority,
            "status": "待处理",
            "description": text,
            "assigned_to": meter["assigned_to"],
            "order_kind": "保养",
            "escalation": None,
            "spare_note": None,
            "check_stage": None,
            "part_name": None,
            "resume_action": None,
        })
    return created


def refresh_first_piece(alert, now=None):
    if alert.get("status") != "待首件":
        return alert
    return _mark_overdue(alert, now or datetime.utcnow())


def annotate_escalation(order, now=None):
    now = now or datetime.utcnow()
    if order.get("status") in ("已完成", "已取消"):
        return order
    if order.get("maintenance_action") == "停机待料":
        order["escalation"] = "缺件，到货后再派工"
        return order
    if order.get("acknowledged"):
        return order
    if order.get("priority") not in ("紧急", "高"):
        return order

    age = now - _naive(order.get("timestamp"))
    note = None
    if order.get("status") == "待处理" and order.get("priority") == "紧急" and age >= timedelta(minutes=15):
        note = "超时未接单"
    elif order.get("status") == "待处理" and order.get("priority") == "高" and age >= timedelta(hours=2):
        note = "超时未接单"
    elif order.get("status") == "进行中":
        limit = RUNNING_LIMITS.get(order.get("maintenance_action"))
        if limit and age >= limit:
            note = "处理超时"
    if note is None:
        return order

    line = line_for_device(order["device_id"])
    bosses = [SUPERVISORS[line["id"]]] if line else []
    if line and line["kind"] == "公用":
        bosses.extend([SUPERVISORS["LINE-MACH"], SUPERVISORS["LINE-ASSY"]])
    order["escalation"] = note + "，已升级" + "、".join(bosses)
    return order


def advance_quality(open_by_order, proposals, monitor_results, now=None):
    """Move each production order along the hold, tightened-inspection, and first-piece states."""
    now = now or datetime.utcnow()
    levels = {item["device_id"]: item.get("alert_level", "正常") for item in monitor_results}
    proposals_by_order = {item["production_order"]: item for item in proposals}
    saved = []
    for order in PRODUCTION_ORDERS:
        current = open_by_order.get(order["order_no"])
        if current and current.get("status") == "待处理":
            current["status"] = "暂停放行" if current.get("alert_level") == "严重" else "加严抽检"
        proposal = proposals_by_order.get(order["order_no"])
        row = _step_quality(current, proposal, levels, now)
        if row:
            saved.append(row)
    return saved


def record_quality_result(alert, result, now=None):
    now = now or datetime.utcnow()
    status = alert.get("status")
    if result == "抽检合格":
        if status != "加严抽检":
            raise ValueError("只有加严抽检可以录入抽检结果")
        alert["sample_passed"] = int(alert.get("sample_passed") or 0) + 1
        if alert["sample_passed"] >= 3:
            alert["status"] = "已关闭"
            alert["action"] = "加严抽检 3 件合格，关闭"
        return alert
    if result == "首件合格":
        if status != "待首件":
            raise ValueError("只有待首件可以录入首件结果")
        alert["status"] = "已放行"
        alert["action"] = "首件合格，可以继续生产"
        alert["escalation"] = None
        alert["timestamp"] = now
        return alert
    if result == "首件不合格":
        if status != "待首件":
            raise ValueError("只有待首件可以录入首件结果")
        alert["status"] = "暂停放行"
        alert["action"] = "首件不合格，继续暂停放行"
        alert["escalation"] = None
        alert["timestamp"] = now
        return alert
    raise ValueError("无法识别的质检结果")


def confirm_retest(order, still_fault):
    if order.get("check_stage") != "待复测" or order.get("status") != "进行中":
        raise ValueError("只有进行中的传感器复测可以确认")
    if still_fault:
        order["check_stage"] = "复测异常"
        order["maintenance_action"] = order.get("resume_action") or "24小时内检修"
        order["status"] = "待处理"
        order["assigned_to"] = assignee_for(order["device_id"])
        order["timestamp"] = datetime.utcnow()
        order["description"] = (order.get("description") or "") + "\n复测确认异常，按原措施继续。"
        order["acknowledged"] = False
        return order
    order["status"] = "已完成"
    order["check_stage"] = "复测正常"
    order["description"] = (order.get("description") or "") + "\n复测正常，不按该结论停机。"
    return order


def confirm_spindle_tool(order, normal):
    if order.get("check_stage") != "待核查刀具" or order.get("status") != "进行中":
        raise ValueError("只有进行中的主轴刀具核查可以确认")
    if normal:
        order["check_stage"] = "轴承"
        order["fault_type"] = "轴承磨损"
        order["maintenance_action"] = "更换零部件"
        order["status"] = "待处理"
        order["assigned_to"] = assignee_for("CNC-001")
        order["timestamp"] = datetime.utcnow()
        order["description"] = (order.get("description") or "") + "\n刀具和锥孔已确认正常，转入主轴轴承判断。"
        order["acknowledged"] = False
        return order
    order["status"] = "已完成"
    order["check_stage"] = "刀具异常"
    order["description"] = (order.get("description") or "") + "\n刀具或锥孔异常，不更换主轴轴承。"
    return order


def receive_spare(order, stocks=None, now=None):
    if order.get("maintenance_action") != "停机待料":
        raise ValueError("只有停机待料可以做到货派工")
    now = now or datetime.utcnow()
    if stocks:
        stock = _match_stock(order, stocks)
        if stock is not None:
            stock["stock"] += 1
    order["maintenance_action"] = order.get("resume_action") or "更换零部件"
    order["assigned_to"] = assignee_for(order["device_id"])
    order["status"] = "待处理"
    order["timestamp"] = now
    order["spare_note"] = "到货已预留 1 件"
    order["escalation"] = None
    order["acknowledged"] = False
    return order


def return_reservation(order, stocks):
    if order.get("status") != "待处理" or order.get("spare_note") != "已预留 1 件":
        return False
    for stock in stocks:
        if stock["part_name"] == order.get("part_name"):
            stock["stock"] += 1
            order["spare_note"] = "预留已退回"
            return True
    return False


def overlay_release(lines, alerts):
    open_alerts = [item for item in alerts if _release_status(item) in ("暂停放行", "待首件", "加严抽检")]
    for line in lines:
        holds = [item for item in open_alerts if item.get("line_id") == line["line_id"]]
        if any(_release_status(item) == "暂停放行" for item in holds):
            line["release"] = "暂停放行"
        elif any(_release_status(item) == "待首件" for item in holds):
            line["release"] = "待首件"
        elif any(_release_status(item) == "加严抽检" for item in holds):
            line["release"] = "加严抽检"
        else:
            line["release"] = "可生产"
    return lines


def _release_status(alert):
    status = alert.get("status")
    if status == "待处理":
        return "暂停放行" if alert.get("alert_level") == "严重" else "加严抽检"
    return status


def _step_quality(current, proposal, levels, now):
    if proposal and proposal.get("status") == "暂停放行":
        row = _copy_alert(current, proposal)
        row["status"] = "暂停放行"
        row["sample_passed"] = 0
        row["escalation"] = None
        return row
    if proposal and proposal.get("status") == "加严抽检":
        if current and current.get("status") == "待首件":
            return _mark_overdue(current, now)
        if current and current.get("status") == "暂停放行" and not _causes_clear(current, levels):
            current["detail"] = proposal.get("detail") or current.get("detail")
            return current
        if current and current.get("status") == "暂停放行" and _causes_clear(current, levels):
            row = _copy_alert(current, proposal)
            row["status"] = "加严抽检"
            row["sample_passed"] = int(current.get("sample_passed") or 0)
            return row
        row = _copy_alert(current, proposal)
        row["status"] = "加严抽检"
        if not current or current.get("status") != "加严抽检":
            row["sample_passed"] = 0
        return row
    if current and current.get("status") == "暂停放行" and _causes_clear(current, levels):
        current["status"] = "待首件"
        current["action"] = "设备已恢复，待首件合格后再放行"
        current["timestamp"] = now
        current["escalation"] = None
        return _mark_overdue(current, now)
    if current and current.get("status") == "待首件":
        return _mark_overdue(current, now)
    if current and current.get("status") == "加严抽检":
        return current
    return None


def _mark_overdue(alert, now):
    started = _naive(alert.get("timestamp"))
    if alert.get("status") == "待首件" and started and now - started >= timedelta(minutes=30):
        line = next(item for item in LINES if item["id"] == alert.get("line_id"))
        boss = SUPERVISORS[line["id"]]
        alert["escalation"] = f"超时未录入，已通知{INSPECTOR}和{boss}"
    return alert


def _copy_alert(current, proposal):
    row = dict(proposal)
    if current:
        row["id"] = current.get("id")
        row["timestamp"] = current.get("timestamp")
        row["sample_passed"] = current.get("sample_passed") or 0
    else:
        row["id"] = None
        row["timestamp"] = datetime.utcnow()
    return row


def _causes_clear(alert, levels):
    raw = alert.get("cause_devices") or ""
    devices = [item for item in raw.split(",") if item]
    if not devices:
        return True
    return all(levels.get(device_id, "正常") == "正常" for device_id in devices)


def _needs_stock(order):
    action = order.get("maintenance_action")
    fault = order.get("fault_type")
    if action in ("降载运行", "继续运行", "24小时内检修", TOOL_ACTION, RETEST_ACTION, "保养预警", "保养超期"):
        return False
    if action == "更换零部件":
        return True
    return action == "立即停机" and fault in STOCK_FAULTS


def _match_stock(order, stocks):
    device = device_by_id().get(order["device_id"], {})
    fault = order.get("fault_type")
    for stock in stocks:
        if stock.get("device_id") and stock["device_id"] == order["device_id"] and stock["fault_type"] == fault:
            return stock
    for stock in stocks:
        if not stock.get("device_id") and stock.get("device_type") == device.get("type") and stock["fault_type"] == fault:
            return stock
    return None


def _blank_order(device_id, level):
    return {
        "order_number": _order_number("WO", device_id, datetime.utcnow()),
        "device_id": device_id,
        "timestamp": datetime.utcnow(),
        "fault_type": "主轴核查",
        "maintenance_action": TOOL_ACTION,
        "priority": "紧急" if level == "严重" else "高",
        "status": "待处理",
        "description": "",
        "assigned_to": assignee_for(device_id),
        "order_kind": "故障",
        "escalation": None,
        "spare_note": None,
        "check_stage": None,
        "part_name": None,
        "resume_action": None,
    }


def _rewrite_spindle(order, fault_type, action, stage, assigned, priority, text):
    order["fault_type"] = fault_type
    order["maintenance_action"] = action
    order["check_stage"] = stage
    order["assigned_to"] = assigned
    order["priority"] = priority
    order["spare_note"] = None
    order["part_name"] = None
    order["description"] = text


def _device_name(device_id):
    device = device_by_id().get(device_id)
    return device["name"] if device else device_id


def _order_number(prefix, device_id, now):
    return f"{prefix}-{device_id}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"


def _naive(value):
    if value is None:
        return datetime.utcnow()
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", ""))
    if getattr(value, "tzinfo", None) is not None:
        return value.replace(tzinfo=None)
    return value


def _worst(left, right):
    rank = {"正常": 0, "警告": 1, "严重": 2}
    return left if rank.get(left, 0) >= rank.get(right, 0) else right


def mark_repeat_faults(orders, history, now=None):
    """Flag a fault that already occurred for the same device within 7 days."""
    now = now or datetime.utcnow()
    window_start = now - REPEAT_WINDOW
    for order in orders:
        if order.get("order_kind") == "保养":
            continue
        fault = order.get("fault_type")
        if not fault or fault == "正常":
            continue
        prior = 0
        for item in history:
            happened = _naive(item.get("timestamp"))
            if happened < window_start or happened > now:
                continue
            if item.get("device_id") == order.get("device_id") and item.get("fault_type") == fault:
                prior += 1
        if prior:
            order["repeat_note"] = f"7 天内第 {prior + 1} 次{fault}"
            order["priority"] = PRIORITY_UP.get(order.get("priority"), order.get("priority"))
    return orders


def attach_line_loss(lines, batches=None):
    """Price the pieces still open while a production line cannot release."""
    if batches is None:
        batches = [{**item, "remaining": item["quantity"]} for item in PRODUCTION_ORDERS]
    for line in lines:
        owned = [item for item in batches if item.get("line_id") == line["line_id"]]
        line["batches"] = owned
        if line.get("release") not in ("暂停放行", "待首件"):
            line["loss_pieces"] = 0
            line["loss_amount"] = 0
            continue
        line["loss_pieces"] = sum(int(item.get("remaining", item["quantity"])) for item in owned)
        line["loss_amount"] = sum(
            int(item.get("remaining", item["quantity"])) * item["unit_price"] for item in owned
        )
    return lines


def report_output(batch, pieces):
    """Record finished pieces against the open batch. Loss follows what is left."""
    count = int(pieces)
    remaining = int(batch.get("remaining", batch["quantity"]))
    if count <= 0:
        raise ValueError("完工件数要大于 0")
    if count > remaining:
        raise ValueError(f"剩余 {remaining} 件，不能报工 {count} 件")
    batch["remaining"] = remaining - count
    return batch


def calibration_schedule(today=None, stored=None):
    today = today or date.today()
    stored_map = {}
    for item in stored or []:
        due = item["due_date"]
        if isinstance(due, str):
            due = date.fromisoformat(due[:10])
        stored_map[(item["device_id"], item["channel"])] = due
    rows = []
    for device in DEVICES:
        for channel in CALIBRATION_CHANNELS:
            due = stored_map.get(
                (device["id"], channel),
                CALIBRATION_OVERRIDES.get((device["id"], channel), CALIBRATION_DEFAULT),
            )
            days = (due - today).days
            if days < 0:
                state = "超期"
            elif days <= CALIBRATION_SOON_DAYS:
                state = "即将到期"
            else:
                state = "有效"
            rows.append({
                "device_id": device["id"],
                "device_name": device["name"],
                "channel": channel,
                "due_date": due.isoformat(),
                "state": state,
            })
    return rows


def device_calibration(device_id, today=None, stored=None):
    rows = [item for item in calibration_schedule(today, stored) if item["device_id"] == device_id]
    overdue = [item for item in rows if item["state"] == "超期"]
    if overdue:
        channels = "、".join(item["channel"] for item in overdue)
        return {
            "state": "超期",
            "note": f"{channels}传感器超期，先复测，结论仅供参考",
            "channels": [item["channel"] for item in overdue],
        }
    soon = [item for item in rows if item["state"] == "即将到期"]
    if soon:
        return {"state": "即将到期", "note": f"{soon[0]['channel']}传感器将于 {soon[0]['due_date']} 到期"}
    return {"state": "有效", "note": ""}


def build_handover(devices, orders, alerts):
    return {
        "critical_devices": [item for item in devices if item.get("status") == "严重"],
        "urgent_orders": [
            item for item in orders
            if item.get("status") in ("待处理", "进行中") and item.get("priority") == "紧急"
        ],
        "quality_holds": [
            item for item in alerts
            if item.get("status") not in ("已放行", "已关闭")
        ],
    }


def handover_record(sheet):
    """The open items a shift actually leaves for the next one."""
    return {
        "critical_devices": [item.get("device_id") for item in sheet.get("critical_devices") or []],
        "urgent_orders": [item.get("order_number") for item in sheet.get("urgent_orders") or []],
        "quality_holds": [item.get("production_order") for item in sheet.get("quality_holds") or []],
        "calibrations": [
            f"{item.get('device_id')} {item.get('channel')}"
            for item in sheet.get("due_calibrations") or []
        ],
    }


def acknowledge_escalation(order):
    note = order.get("escalation") or ""
    if "已升级" not in note:
        raise ValueError("只有已升级的工单可以确认")
    order["acknowledged"] = True
    if "班长已确认" not in note:
        order["escalation"] = note + "；班长已确认"
    return order


def complete_work(order, stocks=None, meter=None):
    """Write a finished order back to the spare ledger and the hour meter."""
    if order.get("order_kind") == "保养" and meter is not None:
        meter["hours"] = 0
    if order.get("spare_note") == "到货已预留 1 件" and stocks:
        stock = _match_stock(order, stocks)
        if stock is not None and stock["stock"] > 0:
            stock["stock"] -= 1
            order["spare_note"] = "到货配件已安装"
    if order.get("check_stage") in ("刀具异常", "复测正常"):
        return None
    if order.get("order_kind") == "保养":
        return "保养"
    if order.get("order_kind") == "能耗":
        return "能耗"
    return "故障"


def renew_calibration(today=None):
    today = today or date.today()
    return today + timedelta(days=CALIBRATION_INTERVAL_DAYS)


def build_energy_orders(records, open_devices, fault_devices, now=None):
    now = now or datetime.utcnow()
    created = []
    for row in records:
        if row.get("status") != "偏高":
            continue
        device_id = row["device_id"]
        if device_id in open_devices or device_id in fault_devices:
            continue
        created.append({
            "order_number": _order_number("EN", device_id, now),
            "device_id": device_id,
            "timestamp": now,
            "fault_type": "能耗偏高",
            "maintenance_action": "降载运行",
            "priority": "中",
            "status": "待处理",
            "description": (
                f"{row['device_name']}电流 {row['current_a']} A，"
                f"功率比基准高 {row['deviation_pct']}%。降载并复查负载。"
            ),
            "assigned_to": assignee_for(device_id),
            "order_kind": "能耗",
            "escalation": None,
            "spare_note": None,
            "check_stage": None,
            "part_name": None,
            "resume_action": None,
            "repeat_note": None,
            "acknowledged": False,
        })
    return created


def sync_line_losses(open_rows, lines, now=None):
    """Open a loss while release is held, and close it once the line can run."""
    now = now or datetime.utcnow()
    by_line = {row["line_id"]: row for row in open_rows}
    changes = []
    for line in lines:
        current = by_line.get(line["line_id"])
        order_no = "、".join(line.get("orders") or [])
        if line.get("loss_amount"):
            if current:
                updated = dict(current)
                updated["pieces"] = line["loss_pieces"]
                updated["amount"] = line["loss_amount"]
                updated["production_order"] = order_no
                updated["status"] = "未结"
                updated["closed_at"] = None
                changes.append(updated)
            else:
                changes.append({
                    "id": None,
                    "line_id": line["line_id"],
                    "production_order": order_no,
                    "pieces": line["loss_pieces"],
                    "amount": line["loss_amount"],
                    "status": "未结",
                    "opened_at": now,
                    "closed_at": None,
                })
        elif current:
            closed = dict(current)
            closed["status"] = "已结"
            closed["closed_at"] = now
            changes.append(closed)
    return changes


def settle_plant(work_orders, sensor_data_list, monitor_results, plant, now=None):
    """Apply spare, maintenance, energy, quality, and loss rules for one diagnosis."""
    plant = plant or {}
    stocks = plant.get("stocks") or []
    energy_records = build_energy_records(sensor_data_list)
    fresh_orders, follow_ups = split_open_faults(work_orders or [], plant.get("open_fault_orders"))
    fault_orders = prepare_fault_orders(
        fresh_orders,
        monitor_results,
        energy_records,
        stocks,
        plant.get("calibrations"),
    )
    mark_repeat_faults(fault_orders, plant.get("fault_history") or [], now)
    meters = plant.get("meters") or []
    pm_orders = build_pm_orders(meters, set(plant.get("open_pm_devices") or []), now)
    fault_devices = {item["device_id"] for item in fault_orders}
    energy_orders = build_energy_orders(
        energy_records,
        set(plant.get("open_energy_devices") or []),
        fault_devices,
        now,
    )
    quality_saved = advance_quality(
        plant.get("open_quality") or {},
        build_quality_alerts(monitor_results),
        monitor_results,
        now,
    )
    lines = attach_line_loss(
        overlay_release(build_line_status(monitor_results), quality_saved),
        plant.get("batches"),
    )
    loss_changes = sync_line_losses(plant.get("open_losses") or [], lines, now)
    for order in fault_orders + pm_orders + energy_orders:
        order.setdefault("acknowledged", False)
        annotate_escalation(order, now)
    return {
        "energy_records": energy_records,
        "fault_orders": fault_orders,
        "pm_orders": pm_orders,
        "energy_orders": energy_orders,
        "quality_saved": quality_saved,
        "lines": lines,
        "loss_changes": loss_changes,
        "stocks": stocks,
        "meters": meters,
        "fault_follow_ups": follow_ups,
    }


def meter_snapshot(meter):
    remaining = round(meter["interval_hours"] - meter["hours"], 1)
    if remaining <= 0:
        state = "超期"
    elif remaining <= meter["interval_hours"] * 0.1:
        state = "预警"
    else:
        state = "未到期"
    return {
        "device_id": meter["device_id"],
        "task": meter["task"],
        "interval_hours": meter["interval_hours"],
        "hours": meter["hours"],
        "remaining_hours": remaining,
        "assigned_to": meter["assigned_to"],
        "state": state,
    }


def describe_sensor_anomalies(temperature, vibration, current, pressure):
    """Same threshold comparisons the monitor uses, as short lines for a saved trace."""
    lines = []
    if temperature >= settings.temp_critical:
        lines.append(_anomaly_line("温度", temperature, settings.temp_critical, "严重"))
    elif temperature >= settings.temp_warning:
        lines.append(_anomaly_line("温度", temperature, settings.temp_warning, "警告"))
    if vibration >= settings.vibration_critical:
        lines.append(_anomaly_line("振动", vibration, settings.vibration_critical, "严重"))
    elif vibration >= settings.vibration_warning:
        lines.append(_anomaly_line("振动", vibration, settings.vibration_warning, "警告"))
    if current >= settings.current_critical:
        lines.append(_anomaly_line("电流", current, settings.current_critical, "严重"))
    elif current >= settings.current_warning:
        lines.append(_anomaly_line("电流", current, settings.current_warning, "警告"))
    if pressure <= settings.pressure_critical:
        lines.append(_anomaly_line("压力", pressure, settings.pressure_critical, "严重"))
    elif pressure <= settings.pressure_warning:
        lines.append(_anomaly_line("压力", pressure, settings.pressure_warning, "警告"))
    return lines


def _anomaly_line(name, value, threshold, severity):
    return f"{name} {round(float(value), 2)}（{severity}，阈值 {threshold}）"


def _trace_anomaly(anomaly):
    if isinstance(anomaly, str):
        return anomaly
    value = anomaly.get("value")
    if isinstance(value, float):
        value = round(value, 2)
    return f"{anomaly.get('parameter')} {value}（{anomaly.get('severity')}，阈值 {anomaly.get('threshold')}）"


def _brief_order(order):
    return {
        "order_number": order.get("order_number"),
        "device_id": order.get("device_id"),
        "order_kind": order.get("order_kind") or "故障",
        "fault_type": order.get("fault_type"),
        "maintenance_action": order.get("maintenance_action"),
        "priority": order.get("priority"),
        "status": order.get("status"),
        "assigned_to": order.get("assigned_to"),
        "spare_note": order.get("spare_note") or "",
        "part_name": order.get("part_name") or "",
        "check_stage": order.get("check_stage") or "",
    }


def build_workflow_trace(
    monitor_results,
    diagnoses,
    plans,
    orders,
    reports,
    quality,
    lines,
    energy_records,
    recovered=None,
    reused=None,
):
    """Compact record of one diagnosis pass: monitor, diagnose, plan, orders, settle."""
    recovered = list(recovered or [])
    flagged = []
    normal_count = 0
    for item in monitor_results or []:
        anomalies = [_trace_anomaly(row) for row in item.get("anomalies") or []]
        note = item.get("recovery_note") or ""
        if item.get("alert_level") == "正常" and not note:
            normal_count += 1
            continue
        flagged.append({
            "device_id": item.get("device_id"),
            "alert_level": item.get("alert_level"),
            "anomalies": anomalies,
            "recovery_note": note,
        })
    diagnosis_rows = [
        {
            "device_id": item.get("device_id"),
            "alert_level": item.get("alert_level"),
            "primary_fault": item.get("primary_fault"),
            "probability": item.get("primary_probability", 0),
            "detail": item.get("diagnosis_detail") or "",
        }
        for item in diagnoses or []
    ]
    plan_rows = [
        {
            "device_id": item.get("device_id"),
            "primary_fault": item.get("primary_fault"),
            "maintenance_action": item.get("maintenance_action"),
            "priority": item.get("priority"),
            "estimated_cost": item.get("estimated_cost") or "",
            "estimated_time": item.get("estimated_time") or "",
            "strategy": item.get("strategy") or "",
        }
        for item in plans or []
    ]
    order_rows = [_brief_order(item) for item in orders or []]
    abnormal = sum(1 for item in monitor_results or [] if item.get("alert_level") != "正常")
    summary = (
        f"检查 {len(monitor_results or [])} 台，异常 {abnormal} 台，"
        f"诊断 {len(diagnosis_rows)} 台，本轮新建工单 {len(order_rows)} 张"
    )
    if recovered:
        summary += "，恢复采样 " + "、".join(recovered)
    reused = list(reused or [])
    if reused:
        summary += f"，沿用未关闭工单 {len(reused)} 张"
    return {
        "summary": summary,
        "recovered_devices": recovered,
        "normal_count": normal_count,
        "monitor": flagged,
        "diagnoses": diagnosis_rows,
        "plans": plan_rows,
        "reports": [
            {
                "report_type": item.get("report_type"),
                "title": item.get("title"),
                "summary": item.get("summary") or "",
            }
            for item in reports or []
        ],
        "orders": [row for row in order_rows if row["order_kind"] == "故障"],
        "pm_orders": [row for row in order_rows if row["order_kind"] == "保养"],
        "energy_orders": [row for row in order_rows if row["order_kind"] == "能耗"],
        "quality": [
            {
                "production_order": item.get("production_order"),
                "product": item.get("product"),
                "status": item.get("status"),
                "action": item.get("action"),
                "cause_devices": item.get("cause_devices") or "",
            }
            for item in quality or []
        ],
        "lines": [
            {
                "line_name": item.get("line_name"),
                "status": item.get("status"),
                "release": item.get("release") or "",
                "loss_amount": item.get("loss_amount") or 0,
                "loss_status": item.get("loss_status"),
            }
            for item in lines or []
        ],
        "reused_orders": reused,
        "energy_high": [
            {
                "device_id": item.get("device_id"),
                "power_kw": item.get("power_kw"),
                "deviation_pct": item.get("deviation_pct"),
                "status": item.get("status"),
            }
            for item in energy_records or []
            if item.get("status") == "偏高"
        ],
    }
