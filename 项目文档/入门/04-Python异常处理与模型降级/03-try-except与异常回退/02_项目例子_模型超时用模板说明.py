"""04-03 try-except与异常回退｜项目例子。
输入：先得到润滑不足结论，然后让说明调用成功或抛超时
预期：模型已调用；失败仍出模板，正式结论不变
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from copy import deepcopy
from teaching_core.samples import sample
from teaching_core.rules import diagnose

class ModelClient:

    def __init__(self, fail):
        self.fail = fail
        self.calls = 0

    def invoke(self, prompt):
        self.calls += 1
        try:
            if self.fail:
                raise TimeoutError('教学注入：模型超时')
            return '模拟模型：' + prompt
        except TimeoutError:
            return None

def main():
    conclusion = diagnose(sample('WARNING'))
    before = deepcopy(conclusion)
    for fail in [False, True]:
        client = ModelClient(fail)
        content = client.invoke(conclusion['primary_fault'])
        text = content if content else '模板：' + conclusion['primary_fault']
        print(text)
        assert client.calls == 1 and conclusion == before
        assert text.startswith('模板：' if fail else '模拟模型：')
if __name__ == '__main__':
    main()
