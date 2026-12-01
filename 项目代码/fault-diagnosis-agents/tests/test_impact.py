"""Line, quality, and energy rules stay deterministic."""

from business.impact import build_energy_records, build_line_status, build_quality_alerts


def test_critical_utility_holds_both_production_orders():
    monitors = [
        {"device_id": "COMP-001", "alert_level": "严重"},
        {"device_id": "CNC-001", "alert_level": "正常"},
    ]
    alerts = build_quality_alerts(monitors)
    orders = {item["production_order"] for item in alerts}
    assert orders == {"MO-20261130-01", "MO-20261130-02"}
    assert all(item["alert_level"] == "严重" for item in alerts)
    assert all("暂停" in item["action"] for item in alerts)

    lines = {item["line_id"]: item for item in build_line_status(monitors)}
    assert lines["LINE-UTIL"]["status"] == "严重"
    assert lines["LINE-MACH"]["affected_by_utility"] is True
    assert lines["LINE-MACH"]["status"] == "严重"


def test_warning_on_production_line_tightens_inspection_only():
    monitors = [{"device_id": "CONV-001", "alert_level": "警告"}]
    alerts = build_quality_alerts(monitors)
    assert len(alerts) == 1
    assert alerts[0]["production_order"] == "MO-20261130-02"
    assert "加严抽检" in alerts[0]["action"]


def test_energy_flags_current_above_baseline():
    records = build_energy_records([
        {"device_id": "MOTOR-001", "current": 120},
        {"device_id": "FAN-001", "current": 140},
    ])
    by_device = {item["device_id"]: item for item in records}
    assert by_device["MOTOR-001"]["status"] == "正常"
    assert by_device["FAN-001"]["status"] == "偏高"
    assert by_device["FAN-001"]["power_kw"] > by_device["FAN-001"]["baseline_kw"]
