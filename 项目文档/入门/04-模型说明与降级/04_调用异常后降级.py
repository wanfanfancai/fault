"""案例04-04 调用异常后降级。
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
    transport = FakeTransport(mode="timeout")
    client = SafeClient(transport, configured=True)
    assert client.is_available()  # 请求开始前确实可用，与“无配置”不同。
    text, source = generate_detail(diagnose(sample("WARNING")), client)
    print(source, text, "错误", client.error, "调用次数", transport.calls)
    assert source == "模板" and client.error == "TimeoutError" and transport.calls == 1
    try:
        FakeTransport(mode="timeout").invoke("未经过安全客户端")
    except TimeoutError:
        print("去掉客户端catch，异常就会穿透；捕获责任在SafeClient。")
    else: raise AssertionError("应抛出教学超时")

if __name__ == "__main__": main()
