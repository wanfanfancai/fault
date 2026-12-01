"""02-02 list循环与批量处理｜项目例子。
输入：两台设备，一台正常一台警告
预期：仍逐台用同一监控函数，只有MOTOR-002需要诊断
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from teaching_core.samples import sample
from teaching_core.rules import monitor

def main():
    readings = [sample('NORMAL'), {**sample('WARNING'), 'device_id': 'MOTOR-002'}]
    results = []
    for reading in readings:
        results.append(monitor(reading))
    abnormal = [r['device_id'] for r in results if r['requires_diagnosis']]
    print(results, '要诊断', abnormal)
    assert len(results) == 2 and abnormal == ['MOTOR-002']
if __name__ == '__main__':
    main()
