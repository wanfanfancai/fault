"""案例04-03 无模型配置。
先读同目录讲义对应小节；直接运行会打印观察值并执行断言。
只使用教学数据，不访问真实模型或项目数据库。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "公共代码"))

from teaching_core.samples import sample
from teaching_core.rules import diagnose
from teaching_core.llm import FakeTransport, SafeClient, generate_detail

def main():
    transport = FakeTransport()
    text, source = generate_detail(diagnose(sample("WARNING")), SafeClient(transport, configured=False))
    print(source, text, "调用次数", transport.calls)
    assert source == "模板" and transport.calls == 0

if __name__ == "__main__": main()
