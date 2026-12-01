"""03-03 条件边与统一收口｜通用例子。
输入：80分与50分各运行一次
预期：分支不同，但registered均为True
先看README，预测后运行；main中的断言用于自行检查。
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END

class State(TypedDict, total=False):
    score: float
    passed: bool
    action: str
    registered: bool

def assess(s):
    return {'passed': s['score'] >= 60}

def route(s):
    return 'pass' if s['passed'] else 'retake'

def pass_node(s):
    return {'action': '直接通过'}

def retake(s):
    return {'action': '安排补考'}

def register(s):
    return {'registered': True}

def main():
    g = StateGraph(State)
    for n, f in [('assess', assess), ('pass', pass_node), ('retake', retake), ('register', register)]:
        g.add_node(n, f)
    g.set_entry_point('assess')
    g.add_conditional_edges('assess', route, {'pass': 'pass', 'retake': 'retake'})
    g.add_edge('pass', 'register')
    g.add_edge('retake', 'register')
    g.add_edge('register', END)
    app = g.compile()
    for score, expected in [(80, '直接通过'), (50, '安排补考')]:
        result = app.invoke({'score': score})
        print(result)
        assert result['action'] == expected and result['registered']
if __name__ == '__main__':
    main()
