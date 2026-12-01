"""案例02-03 强制故障多参数联动。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

import random
from teaching_core.samples import sample
from teaching_core.rules import rule_chain
from teaching_core.simulator import BASE, anomaly_reading

def main():
    fixed = sample("NORMAL")
    fixed.update(temperature=85, vibration=8.5)  # 先固定增量，便于手算。
    print("固定联动", fixed, rule_chain(fixed)["diagnosis"]["primary_fault"])
    row = anomaly_reading(BASE, "bearing_wear", random.Random(42))
    assert row["temperature"] > BASE["base_temp"] and row["vibration"] > BASE["base_vibration"]
    print("注入模式=轴承；实际规则结论=", rule_chain(row)["diagnosis"]["primary_fault"])
    only_temperature = sample("NORMAL"); only_temperature["temperature"] = 85
    assert rule_chain(only_temperature)["diagnosis"]["primary_fault"] == "散热异常"
    print("只升温→散热异常；模式名不是诊断标准答案。")

if __name__ == "__main__": main()
