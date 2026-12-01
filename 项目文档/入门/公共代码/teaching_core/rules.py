"""与工程默认阈值一致的共用规则，供项目例子复用，不连接外部服务。"""

THRESHOLDS = dict(temp_warning=80.0, temp_critical=100.0, vibration_warning=5.0,
                  vibration_critical=8.0, current_warning=150.0, current_critical=200.0,
                  pressure_warning=3.0, pressure_critical=2.0)


def temperature_level(value):
    if value >= THRESHOLDS["temp_critical"]:
        return "严重"
    if value >= THRESHOLDS["temp_warning"]:
        return "警告"
    return "正常"


def monitor(sensor):
    anomalies, level = [], "正常"
    for field, label, prefix, low in [("temperature", "温度", "temp", False),
        ("vibration", "振动", "vibration", False), ("current", "电流", "current", False),
        ("pressure", "压力", "pressure", True)]:
        value = sensor[field]
        warn, crit = THRESHOLDS[prefix + "_warning"], THRESHOLDS[prefix + "_critical"]
        severity = "严重" if (value <= crit if low else value >= crit) else (
            "警告" if (value <= warn if low else value >= warn) else "正常")
        if severity != "正常":
            anomalies.append(dict(parameter=label, value=value,
                                  threshold=crit if severity == "严重" else warn, severity=severity))
            if severity == "严重" or level != "严重":
                level = severity
    return dict(device_id=sensor["device_id"], alert_level=level, anomalies=anomalies,
                anomaly_count=len(anomalies), requires_diagnosis=bool(anomalies))


def bearing_score(temperature, vibration):
    """三个独立if，满足多个条件就累计，不是三选一。"""
    score = 0.0
    if vibration >= THRESHOLDS["vibration_warning"]:
        score += 0.4
    if vibration >= THRESHOLDS["vibration_critical"]:
        score += 0.3
    if temperature >= THRESHOLDS["temp_warning"] and vibration >= THRESHOLDS["vibration_warning"]:
        score += 0.2
    return score


def fault_scores(sensor):
    t, v, c, p = (sensor[k] for k in ("temperature", "vibration", "current", "pressure"))
    tw, tc = THRESHOLDS["temp_warning"], THRESHOLDS["temp_critical"]
    vw, vc = THRESHOLDS["vibration_warning"], THRESHOLDS["vibration_critical"]
    cw, cc = THRESHOLDS["current_warning"], THRESHOLDS["current_critical"]
    pw, pc = THRESHOLDS["pressure_warning"], THRESHOLDS["pressure_critical"]
    scores = {"轴承磨损": bearing_score(t, v), "过载运行": 0.0, "散热异常": 0.0,
              "润滑不足": 0.0, "泄漏故障": 0.0}
    if c >= cw: scores["过载运行"] += 0.3
    if c >= cc: scores["过载运行"] += 0.3
    if t >= tw + 5 and c >= cw: scores["过载运行"] += 0.2
    if v >= vw * 0.8 and c >= cw: scores["过载运行"] += 0.15
    if t >= tw: scores["散热异常"] += 0.3
    if t >= tc: scores["散热异常"] += 0.4
    if t >= (tw + tc) / 2 and c >= cw - 10: scores["散热异常"] += 0.2
    if v >= vw * 0.8 and t >= tw - 5 and c < cw: scores["润滑不足"] += 0.5
    if v >= (vw + vc) / 2 and c < cw - 10: scores["润滑不足"] += 0.3
    if p <= pw: scores["泄漏故障"] += 0.4
    if p <= pc: scores["泄漏故障"] += 0.4
    if p <= pw and v >= vw * 0.6: scores["泄漏故障"] += 0.15
    return scores


def diagnose(sensor, monitor_result=None):
    m = monitor_result or monitor(sensor)
    raw = fault_scores(sensor)
    total = sum(raw.values())
    scores = {k: v / total for k, v in raw.items()} if total > 1 else dict(raw)
    fault, score = max(scores.items(), key=lambda item: item[1]) if total > 0 else ("正常", 0.0)
    return dict(device_id=sensor["device_id"], alert_level=m["alert_level"],
                raw_scores=raw, total_score=total, fault_probabilities=scores,
                primary_fault=fault, primary_probability=round(score, 3))


def plan(diagnosis):
    level, fault, score = (diagnosis[k] for k in ("alert_level", "primary_fault", "primary_probability"))
    if fault == "正常" or score <= 0:
        action, priority = "继续运行", "低"
    elif level == "严重":
        if fault in ("过载运行", "轴承磨损"):
            action, priority = ("立即停机", "紧急") if score > 0.7 else ("24小时内检修", "高")
        elif fault == "泄漏故障":
            action, priority = "立即停机", "紧急"
        else:
            action, priority = "24小时内检修", "高"
    elif level == "警告":
        if fault == "轴承磨损" and score > 0.6:
            action, priority = "更换零部件", "高"
        elif fault == "过载运行":
            action, priority = "降载运行", "中"
        elif fault in ("润滑不足", "散热异常"):
            action, priority = "24小时内检修", "中"
        else:
            action, priority = "降载运行", "中"
    else:
        action, priority = "继续运行", "低"
    return dict(device_id=diagnosis.get("device_id", "MOTOR-001"), primary_fault=fault,
                maintenance_action=action, priority=priority)


def rule_chain(sensor):
    m = monitor(sensor)
    if not m["requires_diagnosis"]:
        return dict(monitor=m, diagnosis=None, plan=None)
    d = diagnose(sensor, m)
    return dict(monitor=m, diagnosis=d, plan=plan(d))
