"""教学采样，使用独立Random，不依赖环境变量或真实采集。"""
import random

BASE = dict(device_id="MOTOR-001", device_type="电机", base_temp=65.0,
            base_vibration=2.5, base_current=120.0, base_pressure=5.0)
MODES = ("bearing_wear", "cooling_failure", "overload", "leakage", "multi_fault")


def normal_reading(device=BASE, rng=None):
    rng = rng or random.Random()
    return dict(device_id=device["device_id"], device_type=device["device_type"],
        temperature=device["base_temp"] + rng.uniform(-5, 5),
        vibration=device["base_vibration"] + rng.uniform(-0.5, 0.5),
        current=device["base_current"] + rng.uniform(-10, 10),
        pressure=device["base_pressure"] + rng.uniform(-0.5, 0.5))


def anomaly_reading(device=BASE, mode="bearing_wear", rng=None):
    rng = rng or random.Random()
    r = normal_reading(device, rng)
    if mode == "bearing_wear":
        r.update(vibration=device["base_vibration"] + rng.uniform(4, 7),
                 temperature=device["base_temp"] + rng.uniform(10, 20))
    elif mode == "cooling_failure":
        r.update(temperature=device["base_temp"] + rng.uniform(20, 40),
                 current=device["base_current"] + rng.uniform(10, 30))
    elif mode == "overload":
        r.update(current=device["base_current"] + rng.uniform(50, 100),
                 temperature=device["base_temp"] + rng.uniform(15, 25),
                 vibration=device["base_vibration"] + rng.uniform(2, 4))
    elif mode == "leakage":
        r.update(pressure=device["base_pressure"] - rng.uniform(2, 4),
                 vibration=device["base_vibration"] + rng.uniform(1, 2))
    elif mode == "multi_fault":
        r.update(temperature=device["base_temp"] + rng.uniform(30, 50),
                 vibration=device["base_vibration"] + rng.uniform(5, 8),
                 current=device["base_current"] + rng.uniform(60, 120),
                 pressure=device["base_pressure"] - rng.uniform(1, 3))
    else:
        raise ValueError("未知故障注入模式")
    return r


def generate_batch(devices, seed=42, probability=0.15, recovered=(), energy_recovered=()):
    if not 0 <= probability <= 1:
        raise ValueError("注入概率必须在0和1之间")
    rng, rows = random.Random(seed), []
    for device in devices:
        did = device["device_id"]
        if did in recovered:
            row = normal_reading(device, rng)
        elif rng.random() < probability:
            row = anomaly_reading(device, rng.choice(MODES), rng)
        else:
            row = normal_reading(device, rng)
        if did in energy_recovered:
            row["current"] = device["base_current"]
        rows.append(row)
    return rows
