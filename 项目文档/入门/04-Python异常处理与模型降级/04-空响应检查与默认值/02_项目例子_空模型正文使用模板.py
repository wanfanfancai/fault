"""04-04 空响应检查与默认值｜项目例子。
输入：三种无内容响应及一条有效正文
预期：空响应模板回退，有效正文保留，结论始终不变
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from copy import deepcopy
from teaching_core.samples import sample
from teaching_core.rules import diagnose

def explain(result, model_content):
    cleaned = model_content.strip() if isinstance(model_content, str) else ''
    return cleaned if cleaned else '模板：' + result['primary_fault']

def main():
    result = diagnose(sample('WARNING'))
    before = deepcopy(result)
    for content in [None, '', '   ', ' 模拟模型正文 ']:
        text = explain(result, content)
        print(repr(content), '→', text)
        assert text and result == before
        if content in [None, '', '   ']:
            assert text == '模板：润滑不足'
        else:
            assert text == '模拟模型正文'
if __name__ == '__main__':
    main()
