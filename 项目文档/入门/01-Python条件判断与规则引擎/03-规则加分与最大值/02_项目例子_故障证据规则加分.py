"""01-03 规则加分与最大值｜项目例子。
输入：统一WARNING样本和直接送入评分的NORMAL样本
预期：WARNING主故障润滑不足约0.471；全零返回正常
先看README，预测后运行；main中的断言用于自行检查。
"""

# 课堂提示：
# 完整五类规则在公共rules.py，所有章节复用同一份。

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from teaching_core.samples import sample
from teaching_core.rules import fault_scores, diagnose

def main():
    reading = sample('WARNING')
    scores = fault_scores(reading)
    result = diagnose(reading)
    print('原始分', scores, '处理后主故障', result['primary_fault'], result['primary_probability'])
    assert abs(scores['轴承磨损'] - 0.6) < 1e-09
    assert abs(scores['润滑不足'] - 0.8) < 1e-09
    assert result['primary_fault'] == '润滑不足' and result['primary_probability'] == 0.471
    assert diagnose(sample('NORMAL'))['primary_fault'] == '正常'
if __name__ == '__main__':
    main()
