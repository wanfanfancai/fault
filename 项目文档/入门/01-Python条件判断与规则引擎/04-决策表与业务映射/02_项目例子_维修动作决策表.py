"""01-04 决策表与业务映射｜项目例子。
输入：严重轴承0.7与0.701、警告轴承0.6与0.601、严重泄漏
预期：按工程严格大于边界选择检修、停机、降载或换件
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from teaching_core.rules import plan

def main():
    cases = [('严重', '轴承磨损', 0.7, '24小时内检修'), ('严重', '轴承磨损', 0.701, '立即停机'), ('警告', '轴承磨损', 0.6, '降载运行'), ('警告', '轴承磨损', 0.601, '更换零部件'), ('严重', '泄漏故障', 0.4, '立即停机')]
    for severity, fault, score, expected in cases:
        decision = plan(dict(alert_level=severity, primary_fault=fault, primary_probability=score))
        print(severity, fault, score, '→', decision)
        assert decision['maintenance_action'] == expected
if __name__ == '__main__':
    main()
