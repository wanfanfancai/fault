"""04-02 客户端封装与返回值协议｜项目例子。
输入：统一诊断结果和配置/未配置两种客户端
预期：说明来源不同，正式结论相同；无配置不调用
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from copy import deepcopy
from teaching_core.samples import sample
from teaching_core.rules import diagnose

class ModelClient:

    def __init__(self, configured):
        self.configured = configured
        self.calls = 0

    def is_available(self):
        return self.configured

    def invoke(self, prompt):
        self.calls += 1
        return '模拟模型说明：' + prompt

def explain(result, client):
    if client.is_available():
        return (client.invoke(result['primary_fault']), '模拟模型')
    return ('模板说明：' + result['primary_fault'], '模板')

def main():
    result = diagnose(sample('WARNING'))
    before = deepcopy(result)
    for configured, expected_calls in [(True, 1), (False, 0)]:
        client = ModelClient(configured)
        text, source = explain(result, client)
        print(source, text)
        assert client.calls == expected_calls and result == before
if __name__ == '__main__':
    main()
