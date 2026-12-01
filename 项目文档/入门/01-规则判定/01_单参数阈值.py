"""案例01-01 单参数阈值。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.rules import temperature_level

def main():
    # 先手算，再看函数输出；等号也算越线。
    cases = [(79.9, "正常"), (80, "警告"), (99.9, "警告"), (100, "严重")]
    for value, expected in cases:
        actual = temperature_level(value)
        print(value, "→", actual)
        assert actual == expected
    # 练习：先判断>=80，会把100提前判成警告。

if __name__ == "__main__": main()
