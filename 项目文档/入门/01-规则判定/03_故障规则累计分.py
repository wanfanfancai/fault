"""案例01-03 故障规则累计分。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.rules import bearing_score

def main():
    for temperature, vibration in [(70, 4.9), (70, 5), (70, 8), (80, 8)]:
        print(temperature, vibration, "→", bearing_score(temperature, vibration))
    assert bearing_score(70, 4.9) == 0
    assert bearing_score(70, 5) == 0.4
    assert abs(bearing_score(70, 8) - 0.7) < 1e-9
    assert abs(bearing_score(80, 8) - 0.9) < 1e-9
    # 练习：查看公共rules.bearing_score，把独立if与elif的行为作对比。

if __name__ == "__main__": main()
