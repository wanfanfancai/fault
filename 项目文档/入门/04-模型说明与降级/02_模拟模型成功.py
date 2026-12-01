"""案例04-02 模拟模型成功。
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
    conclusion = diagnose(sample("WARNING")); before = deepcopy(conclusion)
    transport = FakeTransport(text="模拟模型故意写错：本次是轴承故障。")
    text, source = generate_detail(conclusion, SafeClient(transport))
    print(source, text)
    assert source == "模拟模型" and transport.calls == 1
    assert conclusion == before and conclusion["primary_fault"] == "润滑不足"
    print("字段不变≠文字一定正确；此例不具备自然语言事实核验。")

if __name__ == "__main__": main()
