"""案例01-02 四路等级合并。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.samples import sample
from teaching_core.rules import monitor

def main():
    for name, expected in [("NORMAL", "正常"), ("WARNING", "警告"), ("CRITICAL", "严重")]:
        result = monitor(sample(name))
        print(name, result)
        assert result["alert_level"] == expected
    mixed = sample("NORMAL")
    mixed.update(temperature=100, current=160)
    assert monitor(mixed)["alert_level"] == "严重"  # 后面的电流警告不能覆盖温度严重。
    for pressure, expected in [(3, "警告"), (3.1, "正常")]:
        reading = sample("NORMAL"); reading["pressure"] = pressure
        assert monitor(reading)["alert_level"] == expected

if __name__ == "__main__": main()
