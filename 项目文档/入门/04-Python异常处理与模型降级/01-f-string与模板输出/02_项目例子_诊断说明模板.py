"""04-01 f-string与模板输出｜项目例子。
输入：统一WARNING正式诊断结果
预期：说明含润滑不足和0.471，正式字段不变
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from copy import deepcopy
from teaching_core.samples import sample
from teaching_core.rules import diagnose

def describe(conclusion):
    return f"设备{conclusion['device_id']}：{conclusion['primary_fault']}，规则分数{conclusion['primary_probability']:.3f}。"

def main():
    result = diagnose(sample('WARNING'))
    before = deepcopy(result)
    text = describe(result)
    print(text)
    assert '润滑不足' in text and '0.471' in text and (result == before)
if __name__ == '__main__':
    main()
