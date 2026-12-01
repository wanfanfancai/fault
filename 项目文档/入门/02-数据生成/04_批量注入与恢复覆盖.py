"""案例02-04 批量注入与恢复覆盖。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.simulator import BASE, generate_batch

def main():
    devices = [dict(BASE), {**BASE, "device_id": "MOTOR-002"}]
    ordinary = generate_batch(devices, seed=42, probability=1)
    recovered = generate_batch(devices, seed=42, probability=1, recovered=("MOTOR-001",))
    assert recovered[0]["temperature"] < 80 and recovered[0]["vibration"] < 5
    # 使用完全相同种子/调用顺序，只覆盖第二台的电流，其余三字段不变。
    energy = generate_batch(devices, seed=42, probability=1, energy_recovered=("MOTOR-002",))
    assert energy[1]["current"] == BASE["base_current"]
    for key in ["temperature", "vibration", "pressure"]: assert energy[1][key] == ordinary[1][key]
    assert generate_batch(devices, seed=42, probability=1) == ordinary  # 移除恢复名单后按普通规则。
    normal = generate_batch(devices, seed=42, probability=0)
    print("注入", ordinary, "故障恢复", recovered, "能耗恢复", energy, "概率0", normal, sep="\n")

if __name__ == "__main__": main()
