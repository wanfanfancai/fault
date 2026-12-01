"""03-02 StateGraph节点与顺序边｜项目例子。
输入：统一WARNING样本
预期：四节点依次执行，润滑不足、24小时内检修
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from typing import TypedDict
from langgraph.graph import StateGraph, END
from teaching_core.samples import sample
from teaching_core.rules import monitor, diagnose, plan

class State(TypedDict, total=False):
    sensor: dict
    monitoring: dict
    diagnosis: dict
    decision: dict
    summary: str
    trace: list

def inspect(s):
    return {'monitoring': monitor(s['sensor']), 'trace': ['巡检']}

def identify(s):
    return {'diagnosis': diagnose(s['sensor'], s['monitoring']), 'trace': s['trace'] + ['诊断']}

def decide(s):
    return {'decision': plan(s['diagnosis']), 'trace': s['trace'] + ['规划']}

def report(s):
    return {'summary': s['diagnosis']['primary_fault'] + '；' + s['decision']['maintenance_action'], 'trace': s['trace'] + ['报告']}

def main():
    g = StateGraph(State)
    names = [('inspect', inspect), ('identify', identify), ('decide', decide), ('report', report)]
    for name, fn in names:
        g.add_node(name, fn)
    g.set_entry_point('inspect')
    for a, b in [('inspect', 'identify'), ('identify', 'decide'), ('decide', 'report')]:
        g.add_edge(a, b)
    g.add_edge('report', END)
    result = g.compile().invoke({'sensor': sample('WARNING')})
    print(result['trace'], result['summary'])
    assert result['trace'] == ['巡检', '诊断', '规划', '报告']
    assert result['decision']['maintenance_action'] == '24小时内检修'
if __name__ == '__main__':
    main()
