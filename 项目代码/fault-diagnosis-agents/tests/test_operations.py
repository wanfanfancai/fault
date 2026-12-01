"""Maintenance, spares, spindle checks, andon, and first-piece rules."""

from datetime import date, datetime, timedelta

from data.plant import DEVICES
from data.sensor_simulator import simulator
from business.operations import (
    acknowledge_escalation,
    advance_quality,
    annotate_escalation,
    apply_spares,
    attach_line_loss,
    build_energy_orders,
    build_handover,
    apply_calibration_gate,
    build_pm_orders,
    confirm_retest,
    handover_record,
    report_output,
    split_open_faults,
    build_workflow_trace,
    complete_work,
    confirm_spindle_tool,
    describe_sensor_anomalies,
    device_calibration,
    mark_repeat_faults,
    prepare_fault_orders,
    receive_spare,
    record_quality_result,
    return_reservation,
    sync_line_losses,
)


def _order(**kwargs):
    base = {
        "order_number": "WO-1",
        "device_id": "FAN-002",
        "timestamp": datetime.utcnow(),
        "fault_type": "轴承磨损",
        "maintenance_action": "更换零部件",
        "priority": "高",
        "status": "待处理",
        "description": "",
        "assigned_to": "技师-李工",
        "order_kind": "故障",
    }
    base.update(kwargs)
    return base


def _stock(**kwargs):
    base = {
        "id": 1,
        "part_name": "风机轴承 6308",
        "device_id": "",
        "device_type": "风机",
        "fault_type": "轴承磨损",
        "stock": 1,
        "lead_days": 3,
    }
    base.update(kwargs)
    return base


def test_spindle_follows_cooling_before_a_bearing_change():
    orders = prepare_fault_orders(
        [_order(device_id="CNC-001", maintenance_action="更换零部件", fault_type="轴承磨损")],
        [
            {"device_id": "CNC-001", "alert_level": "严重"},
            {"device_id": "PUMP-002", "alert_level": "严重"},
        ],
        [],
        [_stock(part_name="主轴轴承组", device_id="CNC-001", device_type="加工中心", stock=0, lead_days=14)],
    )
    spindle = orders[0]
    assert spindle["fault_type"] == "冷却中断"
    assert spindle["assigned_to"] == "技师-李工"
    assert spindle["check_stage"] == "冷却"
    assert spindle["maintenance_action"] == "24小时内检修"


def test_spindle_checks_the_tool_when_utilities_are_normal():
    stocks = [_stock(part_name="主轴轴承组", device_id="CNC-001", device_type="加工中心", stock=0, lead_days=14)]
    orders = prepare_fault_orders(
        [_order(device_id="CNC-001")],
        [{"device_id": "CNC-001", "alert_level": "警告"}],
        [],
        stocks,
    )
    assert orders[0]["check_stage"] == "待核查刀具"
    assert orders[0]["maintenance_action"] == "先核查刀具、刀柄和锥孔"
    assert stocks[0]["stock"] == 0
    assert orders[0].get("spare_note") in (None, "")


def test_confirmed_good_tool_waits_for_the_missing_spindle_bearing():
    order = _order(
        device_id="CNC-001",
        status="进行中",
        check_stage="待核查刀具",
        maintenance_action="先核查刀具、刀柄和锥孔",
    )
    confirm_spindle_tool(order, True)
    stocks = [_stock(part_name="主轴轴承组", device_id="CNC-001", device_type="加工中心", stock=0, lead_days=14)]
    apply_spares([order], stocks)
    assert order["maintenance_action"] == "停机待料"
    assert order["assigned_to"] == "库管-钱工"
    assert "14" in order["spare_note"]


def test_spare_is_reserved_and_returned_before_work_starts():
    stocks = [_stock(stock=1)]
    order = _order()
    apply_spares([order], stocks)
    assert stocks[0]["stock"] == 0
    assert order["spare_note"] == "已预留 1 件"
    assert return_reservation(order, stocks) is True
    assert stocks[0]["stock"] == 1


def test_missing_part_does_not_use_the_repair_timer():
    order = _order(
        maintenance_action="停机待料",
        priority="紧急",
        timestamp=datetime.utcnow() - timedelta(hours=2),
        device_id="PUMP-002",
    )
    annotate_escalation(order)
    assert order["escalation"] == "缺件，到货后再派工"
    receive_spare(order)
    assert order["assigned_to"] == "技师-李工"
    assert order["status"] == "待处理"


def test_urgent_utility_order_escalates_to_three_supervisors():
    order = _order(
        priority="紧急",
        timestamp=datetime.utcnow() - timedelta(minutes=16),
        device_id="FAN-002",
    )
    annotate_escalation(order)
    assert "孙班" in order["escalation"]
    assert "赵班" in order["escalation"]
    assert "周班" in order["escalation"]


def test_runtime_meters_open_warning_orders_for_due_equipment():
    now = datetime(2026, 11, 30, 12, 0, 0)
    meters = [
        {"device_id": "CNC-001", "task": "主轴润滑，并检查气封", "interval_hours": 500, "hours": 470, "assigned_to": "高级技师-张工", "updated_at": now - timedelta(hours=1)},
        {"device_id": "PUMP-001", "task": "盘根和联轴器", "interval_hours": 720, "hours": 400, "assigned_to": "技师-李工"},
        {"device_id": "COMP-001", "task": "油分芯、干燥机排水", "interval_hours": 2000, "hours": 2000, "assigned_to": "技师-李工", "updated_at": now - timedelta(minutes=2)},
    ]
    created = build_pm_orders(meters, set(), now)
    by_device = {item["device_id"]: item for item in created}
    assert meters[0]["hours"] == 471
    assert meters[1]["hours"] == 400
    assert meters[2]["hours"] == 2000
    assert by_device["CNC-001"]["maintenance_action"] == "保养预警"
    assert by_device["CNC-001"]["priority"] == "中"
    assert "PUMP-001" not in by_device
    assert by_device["COMP-001"]["maintenance_action"] == "降载运行"


def test_recovered_hold_waits_for_a_first_piece():
    current = {
        "id": 7,
        "production_order": "MO-20261130-01",
        "status": "暂停放行",
        "alert_level": "严重",
        "cause_devices": "PUMP-002,FAN-002",
        "line_id": "LINE-MACH",
        "timestamp": datetime.utcnow() - timedelta(hours=1),
        "sample_passed": 0,
    }
    saved = advance_quality(
        {"MO-20261130-01": current},
        [],
        [{"device_id": "PUMP-002", "alert_level": "正常"}, {"device_id": "FAN-002", "alert_level": "正常"}],
    )
    assert saved[0]["status"] == "待首件"
    record_quality_result(saved[0], "首件不合格")
    assert saved[0]["status"] == "暂停放行"
    saved[0]["status"] = "待首件"
    record_quality_result(saved[0], "首件合格")
    assert saved[0]["status"] == "已放行"


def test_tightened_inspection_closes_after_three_passes():
    alert = {"status": "加严抽检", "sample_passed": 0}
    record_quality_result(alert, "抽检合格")
    record_quality_result(alert, "抽检合格")
    assert alert["status"] == "加严抽检"
    record_quality_result(alert, "抽检合格")
    assert alert["status"] == "已关闭"


def test_repeat_fault_counts_the_same_device_within_seven_days():
    now = datetime(2026, 11, 30, 12, 0, 0)
    order = _order(device_id="PUMP-002", fault_type="过载运行", timestamp=now)
    history = [
        {"device_id": "PUMP-002", "fault_type": "过载运行", "timestamp": now - timedelta(days=2)},
        {"device_id": "PUMP-002", "fault_type": "过载运行", "timestamp": now - timedelta(days=8)},
        {"device_id": "FAN-002", "fault_type": "过载运行", "timestamp": now - timedelta(days=1)},
    ]
    mark_repeat_faults([order], history, now)
    assert order["repeat_note"] == "7 天内第 2 次过载运行"
    assert order["priority"] == "紧急"


def test_line_loss_uses_the_held_order_price():
    lines = attach_line_loss([
        {"line_id": "LINE-MACH", "release": "暂停放行"},
        {"line_id": "LINE-ASSY", "release": "可生产"},
    ])
    assert lines[0]["loss_pieces"] == 480
    assert lines[0]["loss_amount"] == 480 * 86
    assert lines[1]["loss_amount"] == 0
    batch = {"order_no": "MO-20261130-01", "line_id": "LINE-MACH", "quantity": 480, "remaining": 480, "unit_price": 86}
    report_output(batch, 80)
    reduced = attach_line_loss([{"line_id": "LINE-MACH", "release": "暂停放行"}], [batch])
    assert reduced[0]["loss_pieces"] == 400
    assert reduced[0]["loss_amount"] == 400 * 86


def test_overdue_sensor_marks_the_conclusion_as_reference_only():
    cnc = device_calibration("CNC-001", date(2026, 11, 30))
    fan = device_calibration("FAN-001", date(2026, 11, 30))
    motor = device_calibration("MOTOR-002", date(2026, 11, 30))
    assert cnc["state"] == "超期"
    assert "振动" in cnc["note"]
    assert "仅供参考" in cnc["note"]
    assert fan["state"] == "即将到期"
    assert motor["state"] == "有效"


def test_handover_keeps_open_critical_work_and_quality():
    sheet = build_handover(
        [{"device_id": "FAN-002", "status": "严重"}, {"device_id": "CNC-001", "status": "正常"}],
        [
            {"order_number": "WO-1", "priority": "紧急", "status": "待处理"},
            {"order_number": "WO-2", "priority": "紧急", "status": "已完成"},
            {"order_number": "WO-3", "priority": "高", "status": "待处理"},
        ],
        [
            {"id": 1, "status": "待首件"},
            {"id": 2, "status": "已放行"},
        ],
    )
    assert [item["device_id"] for item in sheet["critical_devices"]] == ["FAN-002"]
    assert [item["order_number"] for item in sheet["urgent_orders"]] == ["WO-1"]
    assert [item["id"] for item in sheet["quality_holds"]] == [1]


def test_first_piece_escalates_after_thirty_minutes():
    current = {
        "id": 8,
        "production_order": "MO-20261130-02",
        "status": "待首件",
        "line_id": "LINE-ASSY",
        "timestamp": datetime.utcnow() - timedelta(minutes=31),
        "cause_devices": "CONV-001",
        "sample_passed": 0,
    }
    saved = advance_quality({"MO-20261130-02": current}, [], [])
    assert "陈工" in saved[0]["escalation"]
    assert "周班" in saved[0]["escalation"]


def test_arrival_adds_stock_and_completion_installs_it():
    stocks = [_stock(stock=0, part_name="风机轴承 6308")]
    order = _order(maintenance_action="停机待料", resume_action="更换零部件", part_name="风机轴承 6308")
    receive_spare(order, stocks)
    assert stocks[0]["stock"] == 1
    assert order["spare_note"] == "到货已预留 1 件"
    assert complete_work(order, stocks) == "故障"
    assert stocks[0]["stock"] == 0
    assert order["spare_note"] == "到货配件已安装"


def test_completed_maintenance_resets_the_meter_without_a_recovery_sample():
    meter = {"hours": 480}
    assert complete_work(_order(order_kind="保养"), meter=meter) == "保养"
    assert meter["hours"] == 0
    assert complete_work(_order(check_stage="刀具异常")) is None


def test_acknowledged_escalation_is_not_rewritten():
    order = _order(priority="紧急", timestamp=datetime.utcnow() - timedelta(minutes=20))
    annotate_escalation(order)
    acknowledge_escalation(order)
    note = order["escalation"]
    annotate_escalation(order)
    assert order["escalation"] == note
    assert "班长已确认" in note


def test_line_loss_is_booked_and_then_closed():
    opened = sync_line_losses([], [{
        "line_id": "LINE-MACH",
        "loss_pieces": 480,
        "loss_amount": 480 * 86,
        "orders": ["MO-20261130-01"],
    }])
    assert opened[0]["status"] == "未结"
    assert opened[0]["amount"] == 480 * 86
    closed = sync_line_losses(opened, [{
        "line_id": "LINE-MACH",
        "loss_pieces": 0,
        "loss_amount": 0,
        "orders": ["MO-20261130-01"],
    }])
    assert closed[0]["status"] == "已结"


def test_energy_order_waits_when_the_device_already_has_a_fault_order():
    record = {
        "device_id": "FAN-002",
        "device_name": "空压站排风风机",
        "current_a": 220,
        "deviation_pct": 22.5,
        "status": "偏高",
    }
    assert build_energy_orders([record], set(), {"FAN-002"}) == []
    created = build_energy_orders([record], set(), set())
    assert created[0]["order_kind"] == "能耗"
    assert created[0]["maintenance_action"] == "降载运行"


def test_open_fault_is_kept_and_overdue_channel_waits_for_a_retest():
    fresh, follow_ups = split_open_faults(
        [_order(device_id="MOTOR-002", fault_type="润滑不足")],
        {"MOTOR-002": "WO-OPEN"},
    )
    assert fresh == []
    assert follow_ups[0]["order_number"] == "WO-OPEN"
    assert "润滑不足" in follow_ups[0]["note"]

    order = _order(device_id="CNC-001", fault_type="轴承磨损", maintenance_action="更换零部件")
    apply_calibration_gate(
        [order],
        [{"device_id": "CNC-001", "anomalies": [{"parameter": "振动"}]}],
        [{"device_id": "CNC-001", "channel": "振动", "state": "超期"}],
    )
    assert order["check_stage"] == "待复测"
    assert order["maintenance_action"] == "先复测传感器"
    assert order["part_name"] is None
    order["status"] = "进行中"
    confirm_retest(order, False)
    assert order["status"] == "已完成"
    assert order["check_stage"] == "复测正常"


def test_handover_record_lists_the_items_left_for_the_next_shift():
    record = handover_record({
        "critical_devices": [{"device_id": "CNC-001"}],
        "urgent_orders": [{"order_number": "WO-1"}],
        "quality_holds": [{"production_order": "MO-20261130-01"}],
        "due_calibrations": [{"device_id": "PUMP-002", "channel": "压力"}],
    })
    assert record["critical_devices"] == ["CNC-001"]
    assert record["urgent_orders"] == ["WO-1"]
    assert record["calibrations"] == ["PUMP-002 压力"]


def test_workflow_trace_records_the_devices_that_crossed_a_threshold():
    trace = build_workflow_trace(
        monitor_results=[
            {
                "device_id": "FAN-002",
                "alert_level": "严重",
                "anomalies": [{"parameter": "振动", "value": 9.2, "threshold": 8.0, "severity": "严重"}],
            },
            {"device_id": "PUMP-001", "alert_level": "正常", "anomalies": []},
        ],
        diagnoses=[{
            "device_id": "FAN-002",
            "alert_level": "严重",
            "primary_fault": "轴承磨损",
            "primary_probability": 0.82,
            "diagnosis_detail": "振动偏高",
        }],
        plans=[{
            "device_id": "FAN-002",
            "primary_fault": "轴承磨损",
            "maintenance_action": "更换零部件",
            "priority": "高",
            "estimated_cost": "¥8,000",
            "estimated_time": "4 小时",
            "strategy": "更换轴承",
        }],
        orders=[{
            "order_number": "WO-1",
            "device_id": "FAN-002",
            "order_kind": "故障",
            "fault_type": "轴承磨损",
            "maintenance_action": "更换零部件",
            "priority": "高",
            "status": "待处理",
            "assigned_to": "李工",
            "spare_note": "已预留 1 件",
            "part_name": "风机轴承",
        }],
        reports=[{"report_type": "风险报告", "title": "风险", "summary": "1 台严重"}],
        quality=[{
            "production_order": "MO-1",
            "product": "转向节",
            "status": "暂停放行",
            "action": "暂停",
            "cause_devices": "FAN-002",
        }],
        lines=[{
            "line_name": "机加一线",
            "status": "严重",
            "release": "暂停放行",
            "loss_amount": 41280,
            "loss_status": "未结",
        }],
        energy_records=[{
            "device_id": "FAN-002",
            "power_kw": 12.4,
            "deviation_pct": 18,
            "status": "偏高",
        }],
        recovered=["CNC-001"],
    )
    assert trace["normal_count"] == 1
    assert trace["monitor"][0]["anomalies"][0].startswith("振动 9.2")
    assert trace["orders"][0]["part_name"] == "风机轴承"
    assert "CNC-001" in trace["summary"]
    assert trace["energy_high"][0]["device_id"] == "FAN-002"
    assert describe_sensor_anomalies(70, 1, 20, 6) == []
    assert "温度" in describe_sensor_anomalies(101, 1, 20, 6)[0]


def test_completed_repair_samples_inside_the_normal_band():
    device = next(item for item in DEVICES if item["id"] == "FAN-002")
    reading = next(item for item in simulator.generate_sensor_data(["FAN-002"]) if item["device_id"] == "FAN-002")
    assert abs(reading["temperature"] - device["base_temp"]) <= 6
    assert abs(reading["vibration"] - device["base_vibration"]) <= 1
