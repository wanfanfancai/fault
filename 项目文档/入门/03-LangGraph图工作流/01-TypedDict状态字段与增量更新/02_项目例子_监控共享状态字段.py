"""03-01 TypedDict状态字段与增量更新｜项目例子。
输入：WARNING读数与hours=1
预期：读数保留，新增警告结果，hours更新为1.5；未声明字段丢弃
先看README，预测后运行；main中的断言用于自行检查。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '公共代码'))
from typing import TypedDict
from langgraph.graph import StateGraph, END
from teaching_core.samples import sample
from teaching_core.rules import monitor

class State(TypedDict, total=False):
    sensor_data: dict
    monitor_result: dict
    hours: float

def inspect(state):
    return {'monitor_result': monitor(state['sensor_data']), 'hours': state['hours'] + 0.5, 'forgotten_field': '没有声明就不能依赖它被返回'}

def main():
    g = StateGraph(State)
    g.add_node('inspect', inspect)
    g.set_entry_point('inspect')
    g.add_edge('inspect', END)
    result = g.compile().invoke({'sensor_data': sample('WARNING'), 'hours': 1})
    print('终态字段', list(result), '小时', result['hours'])
    assert result['hours'] == 1.5 and result['monitor_result']['alert_level'] == '警告'
    assert 'sensor_data' in result and 'forgotten_field' not in result
if __name__ == '__main__':
    main()
