"""Plant master data: workshops, lines, devices, and open production orders."""

LINES = [
    {
        "id": "LINE-MACH",
        "name": "机加一线",
        "workshop": "机加车间",
        "kind": "生产",
        "devices": ["CNC-001", "MOTOR-001", "FAN-001"],
    },
    {
        "id": "LINE-ASSY",
        "name": "装配一线",
        "workshop": "装配车间",
        "kind": "生产",
        "devices": ["CONV-001", "MOTOR-002"],
    },
    {
        "id": "LINE-UTIL",
        "name": "公用工程",
        "workshop": "动力站",
        "kind": "公用",
        "devices": ["PUMP-001", "PUMP-002", "COMP-001", "FAN-002"],
    },
]

DEVICES = [
    {"id": "CNC-001", "type": "加工中心", "name": "卧式加工中心主轴", "base_temp": 60, "base_vibration": 1.8, "base_current": 42, "base_pressure": 5.4},
    {"id": "MOTOR-001", "type": "电机", "name": "机加主驱动电机", "base_temp": 65, "base_vibration": 2.5, "base_current": 120, "base_pressure": 5.0},
    {"id": "FAN-001", "type": "风机", "name": "机加排风风机", "base_temp": 55, "base_vibration": 3.0, "base_current": 90, "base_pressure": 4.5},
    {"id": "CONV-001", "type": "输送线", "name": "总装板链减速机", "base_temp": 55, "base_vibration": 2.1, "base_current": 36, "base_pressure": 4.6},
    {"id": "MOTOR-002", "type": "电机", "name": "装配输送电机", "base_temp": 68, "base_vibration": 2.8, "base_current": 125, "base_pressure": 5.2},
    {"id": "PUMP-001", "type": "水泵", "name": "冷却水泵 1#", "base_temp": 60, "base_vibration": 2.0, "base_current": 110, "base_pressure": 6.0},
    {"id": "PUMP-002", "type": "水泵", "name": "循环水泵 2#", "base_temp": 62, "base_vibration": 2.2, "base_current": 115, "base_pressure": 6.2},
    {"id": "COMP-001", "type": "空压机", "name": "厂区空压机", "base_temp": 72, "base_vibration": 2.4, "base_current": 85, "base_pressure": 7.2},
    {"id": "FAN-002", "type": "风机", "name": "空压站排风风机", "base_temp": 58, "base_vibration": 3.2, "base_current": 95, "base_pressure": 4.8},
]

PRODUCTION_ORDERS = [
    {
        "order_no": "MO-20261130-01",
        "line_id": "LINE-MACH",
        "product": "转向节",
        "quantity": 480,
        "unit_price": 86,
        "inspection": "安装孔径、节臂孔位置度、加工表面",
    },
    {
        "order_no": "MO-20261130-02",
        "line_id": "LINE-ASSY",
        "product": "前桥总成",
        "quantity": 220,
        "unit_price": 240,
        "inspection": "合装间隙、连接螺栓力矩",
    },
]

CREWS = {
    "CNC-001": "高级技师-张工",
    "MOTOR-001": "高级技师-张工",
    "MOTOR-002": "高级技师-张工",
    "PUMP-001": "技师-李工",
    "PUMP-002": "技师-李工",
    "COMP-001": "技师-李工",
    "FAN-001": "技师-李工",
    "FAN-002": "技师-李工",
    "CONV-001": "技师-王工",
}

SUPERVISORS = {
    "LINE-MACH": "机加班长-赵班",
    "LINE-ASSY": "装配班长-周班",
    "LINE-UTIL": "动力站班长-孙班",
}

STOREKEEPER = "库管-钱工"
INSPECTOR = "质检-陈工"

SPARE_SEEDS = [
    {"part_name": "主轴轴承组", "device_id": "CNC-001", "device_type": "加工中心", "fault_type": "轴承磨损", "stock": 0, "lead_days": 14},
    {"part_name": "电机轴承 6312", "device_id": "", "device_type": "电机", "fault_type": "轴承磨损", "stock": 2, "lead_days": 3},
    {"part_name": "风机轴承 6308", "device_id": "", "device_type": "风机", "fault_type": "轴承磨损", "stock": 1, "lead_days": 3},
    {"part_name": "机械密封", "device_id": "", "device_type": "水泵", "fault_type": "泄漏故障", "stock": 0, "lead_days": 7},
    {"part_name": "油气分离芯", "device_id": "COMP-001", "device_type": "空压机", "fault_type": "泄漏故障", "stock": 1, "lead_days": 5},
    {"part_name": "减速机轴承", "device_id": "CONV-001", "device_type": "输送线", "fault_type": "轴承磨损", "stock": 1, "lead_days": 5},
]

METER_SEEDS = [
    {"device_id": "CNC-001", "task": "主轴润滑，并检查气封", "interval_hours": 500, "hours": 470, "assigned_to": "高级技师-张工"},
    {"device_id": "COMP-001", "task": "油分芯、干燥机排水", "interval_hours": 2000, "hours": 1960, "assigned_to": "技师-李工"},
    {"device_id": "PUMP-001", "task": "盘根和联轴器", "interval_hours": 720, "hours": 400, "assigned_to": "技师-李工"},
    {"device_id": "PUMP-002", "task": "盘根和联轴器", "interval_hours": 720, "hours": 400, "assigned_to": "技师-李工"},
    {"device_id": "FAN-001", "task": "轴承补脂", "interval_hours": 1000, "hours": 200, "assigned_to": "技师-李工"},
    {"device_id": "FAN-002", "task": "轴承补脂", "interval_hours": 1000, "hours": 200, "assigned_to": "技师-李工"},
    {"device_id": "MOTOR-001", "task": "轴承补脂", "interval_hours": 1500, "hours": 200, "assigned_to": "高级技师-张工"},
    {"device_id": "MOTOR-002", "task": "轴承补脂", "interval_hours": 1500, "hours": 200, "assigned_to": "高级技师-张工"},
    {"device_id": "CONV-001", "task": "减速机换油", "interval_hours": 2000, "hours": 200, "assigned_to": "技师-王工"},
]


def device_by_id():
    return {device["id"]: device for device in DEVICES}


def line_by_id():
    return {line["id"]: line for line in LINES}


def line_for_device(device_id):
    for line in LINES:
        if device_id in line["devices"]:
            return line
    return None
