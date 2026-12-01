"""案例02-01 固定传感器输入。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.samples import sample
from teaching_core.rules import rule_chain

def main():
    for name in ["NORMAL", "WARNING", "CRITICAL"]:
        a, b = rule_chain(sample(name)), rule_chain(sample(name))
        assert a == b
        print(name, "→", a["plan"])
    changed = sample("NORMAL"); changed["pressure"] = 1.8
    assert rule_chain(changed)["diagnosis"]["primary_fault"] == "泄漏故障"

if __name__ == "__main__": main()
