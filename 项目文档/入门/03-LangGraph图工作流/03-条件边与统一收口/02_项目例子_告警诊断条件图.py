"""03-03 条件边与统一收口｜项目例子。
输入：NORMAL与WARNING各运行一次
预期：正常跳过诊断，但两条路径都settled=True
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from typing import TypedDict
from langgraph.graph import StateGraph, END
from teaching_core.samples import sample
from teaching_core.rules import monitor, diagnose

class State(TypedDict, total=False):
    sensor: dict
    monitoring: dict
    diagnosis: dict
    settled: bool
    trace: list

def inspect(s):
    return {'monitoring': monitor(s['sensor']), 'trace': ['巡检']}

def route(s):
    return 'identify' if s['monitoring']['requires_diagnosis'] else 'settle'

def identify(s):
    return {'diagnosis': diagnose(s['sensor'], s['monitoring']), 'trace': s['trace'] + ['诊断']}

def settle(s):
    return {'settled': True, 'trace': s['trace'] + ['结算']}

def main():
    g = StateGraph(State)
    for n, f in [('inspect', inspect), ('identify', identify), ('settle', settle)]:
        g.add_node(n, f)
    g.set_entry_point('inspect')
    g.add_conditional_edges('inspect', route, {'identify': 'identify', 'settle': 'settle'})
    g.add_edge('identify', 'settle')
    g.add_edge('settle', END)
    app = g.compile()
    for name in ['NORMAL', 'WARNING']:
        result = app.invoke({'sensor': sample(name)})
        print(name, result['trace'])
        assert result['settled']
        if name == 'NORMAL':
            assert 'diagnosis' not in result
if __name__ == '__main__':
    main()
