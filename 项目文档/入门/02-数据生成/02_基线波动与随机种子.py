"""案例02-02 基线波动与随机种子。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

import random
from teaching_core.simulator import BASE, normal_reading
from teaching_core.rules import monitor

def main():
    a, b = normal_reading(BASE, random.Random(42)), normal_reading(BASE, random.Random(42))
    print("同种子的两份读数", a, b)
    assert a == b and monitor(a)["alert_level"] == "正常"
    different = normal_reading(BASE, random.Random(7))
    assert a != different
    print("另一种子", different)
    # 练习：改normal_reading的温度噪声区间，观察无故障输入也可能越线。

if __name__ == "__main__": main()
