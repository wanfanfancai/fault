"""案例04-05 空响应与结论一致。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from copy import deepcopy
from teaching_core.samples import sample
from teaching_core.rules import diagnose
from teaching_core.llm import FakeTransport, SafeClient, generate_detail

def main():
    conclusion = diagnose(sample("WARNING")); original = deepcopy(conclusion)
    cases = [("success", True, "模拟模型"), ("success", False, "模板"),
             ("timeout", True, "模板"), ("empty", True, "模板"), ("none", True, "模板")]
    for mode, configured, expected in cases:
        transport = FakeTransport(mode)
        text, source = generate_detail(conclusion, SafeClient(transport, configured))
        print(mode, configured, source, "calls=", transport.calls)
        assert source == expected and text and conclusion == original
        assert transport.calls == (1 if configured else 0)
    print("五条路径的正式结论完全相同。")

if __name__ == "__main__": main()
