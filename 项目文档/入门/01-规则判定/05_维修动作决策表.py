"""案例01-05 维修动作决策表。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.rules import plan

def main():
    cases = [("严重", "轴承磨损", 0.7, "24小时内检修"),
             ("严重", "轴承磨损", 0.701, "立即停机"),
             ("严重", "泄漏故障", 0.4, "立即停机"),
             ("警告", "轴承磨损", 0.6, "降载运行"),
             ("警告", "轴承磨损", 0.601, "更换零部件"),
             ("警告", "润滑不足", 0.471, "24小时内检修")]
    for level, fault, score, expected in cases:
        result = plan(dict(alert_level=level, primary_fault=fault, primary_probability=score))
        print(level, fault, score, "→", result)
        assert result["maintenance_action"] == expected

if __name__ == "__main__": main()
