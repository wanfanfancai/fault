"""03-01 TypedDict状态字段与增量更新｜通用例子。
输入：初始状态只有score=80，节点增量返回passed及未声明temporary
预期：score保留、passed新增、temporary不在终态
先看README，预测后运行；main中的断言用于自行检查。
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END

class State(TypedDict, total=False):
    score: float
    passed: bool

def assess(state):
    return {'passed': state['score'] >= 60, 'temporary': '这个字段没有声明'}

def main():
    g = StateGraph(State)
    g.add_node('assess', assess)
    g.set_entry_point('assess')
    g.add_edge('assess', END)
    result = g.compile().invoke({'score': 80})
    print(result)
    assert result['score'] == 80 and result['passed'] is True
    assert 'temporary' not in result
if __name__ == '__main__':
    main()
