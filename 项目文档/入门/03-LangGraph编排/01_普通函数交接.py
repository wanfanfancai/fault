"""案例03-01 普通函数交接。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.samples import sample
from teaching_core.rules import monitor, diagnose, plan

def main():
    sensor = sample("WARNING")
    m = monitor(sensor)
    d = diagnose(sensor, m)  # 调用者交接，不是Monitor直接调用Diagnose。
    p = plan(d)
    print("输入", sensor, "监控", m, "诊断", d, "规划", p, sep="\n")
    assert d["primary_fault"] == "润滑不足" and p["maintenance_action"] == "24小时内检修"

if __name__ == "__main__": main()
