"""03-04 error字段与失败中止｜项目例子。
输入：让巡检或诊断节点失败，再跑成功路径
预期：失败不产生维修决策或settled成功标志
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
    fail_at: str
    monitoring: dict
    diagnosis: dict
    decision: dict
    error: str
    settled: bool

def guarded(fn, name):

    def run(s):
        if s.get('error'):
            return {}
        try:
            if s.get('fail_at') == name:
                raise RuntimeError(name + '教学故障')
            return fn(s)
        except RuntimeError as exc:
            return {'error': str(exc)}
    return run

def main():
    g = StateGraph(State)
    nodes = {'inspect': lambda s: {'monitoring': monitor(s['sensor'])}, 'identify': lambda s: {'diagnosis': diagnose(s['sensor'], s['monitoring'])}, 'decide': lambda s: {'decision': plan(s['diagnosis'])}, 'settle': lambda s: {'settled': True}}
    for n, f in nodes.items():
        g.add_node(n, guarded(f, n))
    g.set_entry_point('inspect')
    g.add_conditional_edges('inspect', lambda s: 'end' if s.get('error') else 'identify', {'end': END, 'identify': 'identify'})
    g.add_edge('identify', 'decide')
    g.add_edge('decide', 'settle')
    g.add_edge('settle', END)
    app = g.compile()
    for fail_at in ['inspect', 'identify']:
        result = app.invoke({'sensor': sample('WARNING'), 'fail_at': fail_at})
        print(result)
        assert result['error'] and 'decision' not in result and (not result.get('settled'))
    assert app.invoke({'sensor': sample('WARNING')})['settled']
if __name__ == '__main__':
    main()
