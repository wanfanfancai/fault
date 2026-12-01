"""02-01 dict字典与函数传参｜项目例子。
输入：统一WARNING读数字典
预期：返回监控结果；不把结果字段混进原始读数
先看README，预测后运行；main中的断言用于自行检查。
"""

# 课堂提示：
# 每次取副本，别污染后面的课程。

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from teaching_core.samples import sample
from teaching_core.rules import monitor

def main():
    reading = sample('WARNING')
    result = monitor(reading)
    print('输入', reading, '输出', result)
    assert result['device_id'] == reading['device_id'] and result['alert_level'] == '警告'
    assert 'alert_level' not in reading
    changed = sample('WARNING')
    changed['temperature'] = 999
    assert sample('WARNING')['temperature'] == 88
if __name__ == '__main__':
    main()
