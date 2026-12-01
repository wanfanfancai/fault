"""案例01-04 主故障与零分出口。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.samples import sample
from teaching_core.rules import diagnose

def main():
    warning = diagnose(sample("WARNING"))
    critical = diagnose(sample("CRITICAL"))
    normal = diagnose(sample("NORMAL"))  # 刻意直接评分，验证零分保护。
    for result in [warning, critical, normal]:
        print("原始分", result["raw_scores"], "总分", result["total_score"])
        print("正式结果", result["primary_fault"], result["primary_probability"])
    assert warning["primary_fault"] == "润滑不足" and warning["primary_probability"] == 0.471
    assert abs(sum(warning["fault_probabilities"].values()) - 1) < 1e-9
    assert critical["primary_fault"] == "泄漏故障" and critical["primary_probability"] == 0.8
    assert sum(critical["fault_probabilities"].values()) == 0.8  # 小于1不强制归一化。
    assert normal["primary_fault"] == "正常" and normal["primary_probability"] == 0

if __name__ == "__main__": main()
