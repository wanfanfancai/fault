"""三组固定输入；各课程共享，不在编排课里更换诊断规则。"""
from copy import deepcopy

NORMAL = dict(device_id="MOTOR-001", temperature=60.0, vibration=2.0, current=100.0, pressure=5.0)
WARNING = dict(device_id="MOTOR-001", temperature=88.0, vibration=7.2, current=130.0, pressure=4.8)
CRITICAL = dict(device_id="MOTOR-001", temperature=60.0, vibration=2.0, current=100.0, pressure=1.8)


def sample(name="WARNING"):
    """每次给副本，防止一个练习改坏后面课程的输入。"""
    return deepcopy({"NORMAL": NORMAL, "WARNING": WARNING, "CRITICAL": CRITICAL}[name])
